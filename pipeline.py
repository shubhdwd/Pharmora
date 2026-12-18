"""End-to-end Pharmora AI/ML pipeline runner.

Executes:
1. Loads master drugs, pharmacies, suppliers, synthetic 18-month data & sample CSV exports.
2. Runs MedicineMatcher on both messy billing CSV layouts -> review_queue.
3. Builds daily panel (open-day zero fill + stockout censoring imputation) & area signals.
4. Trains (or loads) global XGBoost quantile forecaster (M1) & saves versioned .joblib artifact.
5. Generates 7d/30d P10/P50/P90 forecasts + forecast_error tracking rows.
6. Runs M2 shortage alerts, M3 FEFO expiry alerts, M4 reorder optimiser.
7. Runs M5 demo prescription substitutes & surplus-to-shortage demo matching.
8. Writes outputs/*.json and outputs/*.csv ready for Backend DB seeding.
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import date
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.config import (
    AS_OF_DATE,
    DEMO_MANIFEST_PATH,
    GENERATED_DIR,
    MASTER_DRUGS_PATH,
    MODELS_DIR,
    OUTPUTS_DIR,
    PHARMACIES_PATH,
    SAMPLE_EXPORTS_DIR,
    SUPPLIERS_PATH,
)
from ml.explain import format_top_importances
from ml.expiry import evaluate_expiry_alerts
from ml.features import attach_xgb_features, build_area_signals, build_daily_panel
from ml.forecast import GlobalXGBQuantileForecaster, generate_forecasts
from ml.matcher import MedicineMatcher
from ml.replenish import compute_reorder
from ml.shortage import evaluate_shortage, reconcile_shortage_alerts
from ml.stock_estimator import compute_confidence, score_surplus_matches
from ml.substitutes import recommend_substitutes


def _save_records(records: list[dict], stem: str) -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUTS_DIR / f"{stem}.json", "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)
    pd.DataFrame(records).to_csv(OUTPUTS_DIR / f"{stem}.csv", index=False)


def _lookup_supplier(suppliers_df: pd.DataFrame, pharmacy_id: str, medicine_id: str) -> dict:
    ov = suppliers_df[(suppliers_df["pharmacy_id"] == pharmacy_id) & (suppliers_df["medicine_id"] == medicine_id)]
    if not ov.empty:
        return ov.iloc[0].to_dict()
    df_row = suppliers_df[(suppliers_df["pharmacy_id"] == pharmacy_id) & (suppliers_df["medicine_id"].isna())]
    return df_row.iloc[0].to_dict()


def run_pipeline(retrain: bool = True, as_of_date: date = AS_OF_DATE) -> dict:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load datasets
    drugs_df = pd.read_csv(MASTER_DRUGS_PATH)
    pharmacies_df = pd.read_csv(PHARMACIES_PATH)
    suppliers_df = pd.read_csv(SUPPLIERS_PATH)
    sales_df = pd.read_csv(GENERATED_DIR / "sales_daily.csv")
    batches_df = pd.read_csv(GENERATED_DIR / "stock_batch.csv")
    po_df = pd.read_csv(GENERATED_DIR / "pending_orders.csv")
    search_df = pd.read_csv(GENERATED_DIR / "search_events.csv")
    erx_df = pd.read_csv(GENERATED_DIR / "erx_events.csv")
    alias_df = pd.read_csv(GENERATED_DIR / "medicine_alias_seed.csv")

    with open(DEMO_MANIFEST_PATH, "r", encoding="utf-8") as f:
        demo_manifest = json.load(f)

    # 2. Run MedicineMatcher on both sample messy billing CSV exports
    matcher = MedicineMatcher(drugs_df, alias_df)
    review_queue: list[dict] = []
    match_stats = {"accept": 0, "review": 0, "reject": 0}

    export_specs = [
        (SAMPLE_EXPORTS_DIR / "billing_a_export.csv", "ITEM_DESC"),
        (SAMPLE_EXPORTS_DIR / "billing_b_export.csv", "Product Name"),
    ]
    for path, col in export_specs:
        if not path.exists():
            continue
        edf = pd.read_csv(path)
        for raw in edf[col].dropna().astype(str).tolist():
            res = matcher.match(raw, source_file=path.name)
            match_stats[res["status"]] += 1
            if res["status"] in ("review", "reject"):
                review_queue.append({
                    "id": f"REV-{uuid.uuid5(uuid.NAMESPACE_DNS, f'{path.name}:{raw}').hex[:8].upper()}",
                    "raw_name": res["raw_name"],
                    "extracted_strength": res["extracted_strength"],
                    "extracted_form": res["extracted_form"],
                    "candidate_medicine_id": res["candidate_medicine_id"],
                    "score": res["score"],
                    "status": res["status"],
                    "source_file": res["source_file"],
                })

    # 3. Build daily panel & area signals
    area_weekly, privacy_unmet = build_area_signals(erx_df, search_df)
    panel = build_daily_panel(sales_df, pharmacies_df, drugs_df, as_of_date=as_of_date.isoformat())
    feat_df = attach_xgb_features(panel, area_weekly)

    # 4. Train or load global XGBoost quantile forecaster (M1)
    model_path = MODELS_DIR / "m1_xgb_v1.joblib"
    if retrain or not model_path.exists():
        forecaster = GlobalXGBQuantileForecaster(version="m1_xgb_v1")
        forecaster.fit(feat_df)
        model_path = forecaster.save(MODELS_DIR)
    else:
        forecaster = GlobalXGBQuantileForecaster.load(model_path)

    # 5. Generate forecasts + forecast_error records
    forecasts, error_records = generate_forecasts(feat_df, forecaster=forecaster, as_of_date=as_of_date.isoformat())
    f7_map = {(r["pharmacy_id"], r["medicine_id"]): r for r in forecasts if r["horizon_days"] == 7}
    f30_map = {(r["pharmacy_id"], r["medicine_id"]): r for r in forecasts if r["horizon_days"] == 30}

    # Current stock map & pending PO lookup
    stock_totals = batches_df.groupby(["pharmacy_id", "medicine_id"])["qty"].sum().to_dict()
    po_df["expected_dt"] = pd.to_datetime(po_df["expected_date"]).dt.date
    drugs_map = drugs_df.set_index("id").to_dict("index")

    # Error sigma lookup from latest forecast_error records (abs_error * 1.25 rough proxy)
    err_sigma_map = {
        (e["pharmacy_id"], e["medicine_id"]): float(e["abs_error"]) * 1.25
        for e in error_records
    }

    # 6. M2 Shortage & M4 Reorder Optimiser
    shortage_evals = []
    reorders = []
    for (pid, mid), dr_pairs in [(k, v) for k, v in f7_map.items()]:
        f7 = dr_pairs
        f30 = f30_map[(pid, mid)]
        dr = drugs_map[mid]
        sup = _lookup_supplier(suppliers_df, pid, mid)
        lt = int(sup["lead_time_days"])
        moq = int(sup["moq"])
        rev = int(sup["review_period_days"])
        crit = bool(dr["criticality"])
        cur_stock = float(stock_totals.get((pid, mid), 0.0))

        # Pending POs arriving within lead time L
        po_sub = po_df[
            (po_df["pharmacy_id"] == pid)
            & (po_df["medicine_id"] == mid)
            & (po_df["status"] == "in_transit")
        ]
        pending_within_l = int(
            po_sub[po_sub["expected_dt"] <= pd.Timestamp(as_of_date).date() + pd.Timedelta(days=lt)]["qty"].sum()
        )
        pending_total = int(po_sub["qty"].sum())

        sev_ev = evaluate_shortage(
            pharmacy_id=pid,
            medicine_id=mid,
            current_stock=cur_stock,
            pending_qty_within_l=pending_within_l,
            forecast_7d=f7,
            forecast_30d=f30,
            lead_time_days=lt,
            criticality=crit,
            as_of_date=as_of_date,
        )
        shortage_evals.append(sev_ev)

        rec = compute_reorder(
            pharmacy_id=pid,
            medicine_id=mid,
            current_stock=cur_stock,
            pending_qty=pending_total,
            forecast_7d=f7,
            forecast_30d=f30,
            lead_time_days=lt,
            review_period_days=rev,
            pack_size=int(dr["pack_size"]),
            moq=moq,
            default_shelf_life_days=int(dr["default_shelf_life_days"]),
            criticality=crit,
            recent_error_sigma_l=err_sigma_map.get((pid, mid), 0.0) * (lt / 7.0) ** 0.5,
            days_to_stockout=sev_ev["days_to_stockout"],
            as_of_date=as_of_date,
        )
        reorders.append(rec)

    shortage_alerts = reconcile_shortage_alerts(shortage_evals)

    # 7. M3 Expiry alerts (FEFO)
    expiry_alerts = evaluate_expiry_alerts(batches_df, f30_map, as_of_date=as_of_date)
    all_alerts = shortage_alerts + expiry_alerts

    # 8. Build current stock_state with confidence score for M5 substitutes demo
    ph_coords = {
        r["id"]: (float(r["lat"]), float(r["lng"])) for _, r in pharmacies_df.iterrows()
    }
    ph_sync_mode = pharmacies_df.set_index("id")["sync_mode"].to_dict()
    ph_last_sync = pd.to_datetime(pharmacies_df.set_index("id")["last_sync_at"]).to_dict()
    ref_ts = pd.Timestamp(f"{as_of_date.isoformat()}T14:00:00")

    stock_state: dict[tuple[str, str], dict] = {}
    for _, ph in pharmacies_df.iterrows():
        pid = ph["id"]
        age_h = max(0.0, (ref_ts - ph_last_sync[pid]).total_seconds() / 3600.0)
        cf = compute_confidence(age_h, sync_mode=ph_sync_mode[pid])["confidence"]
        for _, dr in drugs_df.iterrows():
            mid = dr["id"]
            qty = float(stock_totals.get((pid, mid), 0.0))
            st = "Out" if qty <= 0 else ("Low" if qty < float(dr["pack_size"]) * 1.5 else "In stock")
            stock_state[(pid, mid)] = {"status": st, "confidence": cf, "qty": qty}

    # M5 Demo Prescription
    rx_src = demo_manifest["demo_prescription"]["source_pharmacy_id"]
    substitutes_demo = [
        recommend_substitutes(
            source_medicine_id=item["medicine_id"],
            master_drugs=drugs_df,
            source_pharmacy_id=rx_src,
            pharmacies_df=pharmacies_df,
            stock_state=stock_state,
        )
        for item in demo_manifest["demo_prescription"]["items"]
    ]

    # Surplus-to-shortage demo matching from all 15-45d expiry surplus alerts
    surplus_matches = []
    for ea in expiry_alerts:
        if ea["suggested_action"] == "list as surplus":
            listing = {
                "pharmacy_id": ea["pharmacy_id"],
                "medicine_id": ea["medicine_id"],
                "qty": int(round(ea["at_risk_units_p50"])),
                "batch_no": ea["batch_no"],
            }
            # Ensure demo surplus batch uses its listed batch qty if needed
            if ea["batch_no"] == demo_manifest["surplus_to_shortage_pair"]["batch_no"]:
                listing["qty"] = int(demo_manifest["surplus_to_shortage_pair"]["listed_qty"])
            surplus_matches.extend(score_surplus_matches(listing, shortage_alerts, ph_coords))

    # Save outputs as JSON + CSV
    _save_records(forecasts, "forecasts")
    _save_records(all_alerts, "alerts")
    _save_records(reorders, "reorder_suggestions")
    _save_records(review_queue, "review_queue")
    _save_records(error_records, "forecast_error")
    with open(OUTPUTS_DIR / "substitutes_demo.json", "w", encoding="utf-8") as f:
        json.dump(substitutes_demo, f, indent=2)
    with open(OUTPUTS_DIR / "surplus_matches_demo.json", "w", encoding="utf-8") as f:
        json.dump(surplus_matches, f, indent=2)

    tier_counts = pd.Series([r["tier"] for r in forecasts if r["horizon_days"] == 7]).value_counts().to_dict()
    fallback_count = sum(1 for r in forecasts if r["fallback_used"])
    summary = {
        "as_of_date": as_of_date.isoformat(),
        "model_path": str(model_path),
        "model_version": forecaster.version,
        "forecast_rows": len(forecasts),
        "tier_counts_pairs": tier_counts,
        "fallback_rows": fallback_count,
        "shortage_alerts_open": len(shortage_alerts),
        "shortage_high": sum(1 for a in shortage_alerts if a["severity"] == "High"),
        "expiry_alerts_open": len(expiry_alerts),
        "reorder_nonzero": sum(1 for r in reorders if r["recommended_qty"] > 0),
        "review_queue_rows": len(review_queue),
        "match_stats": match_stats,
        "surplus_matches_count": len(surplus_matches),
        "top_feature_importances": format_top_importances(forecaster.feature_importances_, top_n=10),
        "privacy_unmet_rows": len(privacy_unmet),
    }
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    run_pipeline(retrain=True)
