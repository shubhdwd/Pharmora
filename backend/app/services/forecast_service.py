from datetime import date, datetime, timedelta, timezone
import logging
from math import ceil, floor, sqrt
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.alert import Alert
from app.models.base import (
    IngestLog,
    MedicineMaster,
    Pharmacy,
    SalesDaily,
    SearchEvent,
    StockBatch,
    Supplier,
)
from app.models.reservation import Reservation
from app.models.surplus import SurplusListing, SurplusRequest
from app.services import ml_forecaster
from app.services.inventory_service import get_active_batches
from app.services.search import find_nearby_pharmacies

logger = logging.getLogger("medisyn.forecast")

ML_HISTORY_DAYS = 120


def _prefetch_pharmacy_context(db: Session, pharmacy: Pharmacy, *, days: int = 90) -> dict:
    """Prefetch batches, 90d sales, active reservation holds, supplier, and 30d unmet counts in 5 bulk queries."""
    today = date.today()
    end_d = today - timedelta(days=1)
    start_d = end_d - timedelta(days=days - 1)
    now_utc = datetime.now(timezone.utc)
    now_naive = now_utc.replace(tzinfo=None)
    since_30 = now_utc - timedelta(days=30)

    # 1. Batches for this pharmacy (including 0-qty to surface out-of-stock medicines)
    raw_batches = (
        db.query(StockBatch)
        .filter(
            StockBatch.pharmacy_id == pharmacy.id,
            StockBatch.is_quarantined.is_(False),
        )
        .order_by(StockBatch.expiry_date.asc())
        .all()
    )
    all_pharmacy_med_ids: set[str] = set()
    batches_by_med: dict[str, list[StockBatch]] = {}
    for b in raw_batches:
        all_pharmacy_med_ids.add(b.medicine_id)
        if b.quantity > 0:
            batches_by_med.setdefault(b.medicine_id, []).append(b)

    # 2. Medicines (full catalog for 50+ stocked pharmacies so newly added/out-of-stock meds appear, or scoped IDs for small sets)
    if len(all_pharmacy_med_ids) >= 50:
        meds = db.query(MedicineMaster).order_by(MedicineMaster.brand_name.asc()).limit(500).all()
    elif all_pharmacy_med_ids:
        meds = (
            db.query(MedicineMaster)
            .filter(MedicineMaster.id.in_(list(all_pharmacy_med_ids)))
            .order_by(MedicineMaster.brand_name.asc())
            .all()
        )
    else:
        meds = db.query(MedicineMaster).order_by(MedicineMaster.brand_name.asc()).limit(120).all()

    # 3. SalesDaily in bulk (120d so the ML model has its 56-day feature windows + WAPE checkpoints)
    ml_start_d = end_d - timedelta(days=ML_HISTORY_DAYS - 1)
    sales_rows = (
        db.query(
            SalesDaily.medicine_id,
            SalesDaily.sale_date,
            SalesDaily.units_sold,
            SalesDaily.stockout_flag,
        )
        .filter(
            SalesDaily.pharmacy_id == pharmacy.id,
            SalesDaily.sale_date >= min(start_d, ml_start_d),
            SalesDaily.sale_date <= end_d,
        )
        .all()
    )
    sales_by_med: dict[str, dict[date, int]] = {}
    stockout_by_med: dict[str, set[date]] = {}
    for mid, sd, units, so in sales_rows:
        sales_by_med.setdefault(mid, {})[sd] = max(0, int(units or 0))
        if so:
            stockout_by_med.setdefault(mid, set()).add(sd)

    # 4. Active confirmed/ready reservation holds grouped by medicine
    res_rows = db.execute(
        select(Reservation.medicine_id, func.coalesce(func.sum(Reservation.quantity), 0))
        .where(
            Reservation.pharmacy_id == pharmacy.id,
            Reservation.status.in_(["confirmed", "ready"]),
            or_(
                Reservation.expires_at.is_(None),
                Reservation.expires_at > now_utc,
                Reservation.expires_at > now_naive,
            ),
        )
        .group_by(Reservation.medicine_id)
    ).all()
    reserved_by_med = {mid: int(qty or 0) for mid, qty in res_rows}

    # 5. Primary supplier + 30d unmet searches grouped by medicine
    sup = db.scalar(
        select(Supplier)
        .where(
            Supplier.is_active.is_(True),
            or_(Supplier.pharmacy_id == pharmacy.id, Supplier.pharmacy_id.is_(None)),
        )
        .order_by(Supplier.pharmacy_id.desc(), Supplier.lead_time_days.asc())
    )
    lead_days = int(sup.lead_time_days) if sup else 3
    sup_name = sup.name if sup else "Primary Distributor"

    unmet_rows = db.execute(
        select(SearchEvent.medicine_id, func.count())
        .where(
            SearchEvent.area_cell == pharmacy.area_cell,
            SearchEvent.found.is_(False),
            SearchEvent.medicine_id.is_not(None),
            SearchEvent.created_at >= since_30,
        )
        .group_by(SearchEvent.medicine_id)
    ).all()
    unmet_by_med = {mid: int(cnt or 0) for mid, cnt in unmet_rows}

    # 6. Trained M1 XGBoost forecasts for every medicine (tiered, with fallback ladder)
    ml_forecasts: dict[str, ml_forecaster.PairForecast] = {}
    try:
        series_by_med = {}
        static_by_med = {}
        for med in meds:
            by_day = sales_by_med.get(med.id, {})
            so_days = stockout_by_med.get(med.id, set())
            series_by_med[med.id] = [
                (ml_start_d + timedelta(days=i),
                 float(by_day.get(ml_start_d + timedelta(days=i), 0)),
                 (ml_start_d + timedelta(days=i)) in so_days)
                for i in range(ML_HISTORY_DAYS)
            ]
            static_by_med[med.id] = ml_forecaster.static_features(
                category=med.category,
                criticality=med.criticality,
                area_unmet_week=unmet_by_med.get(med.id, 0) / (30 / 7),
            )
        ml_forecasts = ml_forecaster.forecast_series(series_by_med, static_by_med, as_of=end_d)
    except Exception:  # never break dashboards because of the model
        logger.exception("M1 model inference failed; using statistical estimator")
        ml_forecasts = {}

    return {
        "ml_forecasts": ml_forecasts,
        "meds": meds,
        "batches_by_med": batches_by_med,
        "sales_by_med": sales_by_med,
        "reserved_by_med": reserved_by_med,
        "lead_days": lead_days,
        "sup_name": sup_name,
        "unmet_by_med": unmet_by_med,
        "start_d": start_d,
        "days": days,
    }


def _compute_daily_and_trend(sales: list[tuple[date, int]]) -> tuple[float, float, float, dict[int, float]]:
    n = len(sales)
    vals = [v for _, v in sales]
    non_zero_days = sum(1 for v in vals if v > 0)

    overall_avg = (sum(vals) / max(n, 1)) if vals else 0.0
    weekday_weights: dict[int, float] = {}
    for wd in range(7):
        wd_vals = [v for d, v in sales if d.weekday() == wd]
        wd_avg = sum(wd_vals) / max(len(wd_vals), 1)
        weekday_weights[wd] = (wd_avg / overall_avg) if overall_avg > 0 else 1.0

    recent_28 = [v / max(weekday_weights[d.weekday()], 0.25) for d, v in sales[-28:]]
    prior_28 = [v / max(weekday_weights[d.weekday()], 0.25) for d, v in sales[-56:-28]] if n >= 56 else recent_28

    avg_recent = sum(recent_28) / max(len(recent_28), 1)
    avg_prior = sum(prior_28) / max(len(prior_28), 1)
    trend = max(0.7, min(1.45, avg_recent / avg_prior)) if avg_prior > 0 else 1.0

    last14 = vals[-14:] if vals else [0]
    base_rate = (sum(last14) / max(len(last14), 1)) * 0.6 + avg_recent * 0.4
    if non_zero_days == 0:
        base_rate = 0.0

    mean14 = sum(last14) / max(len(last14), 1)
    variance = sum((x - mean14) ** 2 for x in last14) / max(len(last14), 1)
    std_dev = sqrt(variance)
    return base_rate, trend, std_dev, weekday_weights


def _build_from_context(
    pharmacy: Pharmacy,
    medicine: MedicineMaster,
    ctx: dict,
    *,
    horizon: int = 7,
) -> tuple[dict, dict, list[tuple[date, int]], dict[int, float]]:
    today = date.today()
    batches = ctx["batches_by_med"].get(medicine.id, [])
    reserved = ctx["reserved_by_med"].get(medicine.id, 0)
    total_qty = max(0, sum(max(0, b.quantity) for b in batches) - reserved)

    settings_json = pharmacy.settings_json or {}
    marked_out_map = settings_json.get("markedOut") if isinstance(settings_json, dict) else {}
    marked_out = bool((marked_out_map or {}).get(medicine.id, False))

    lead_days = ctx["lead_days"]
    sup_name = ctx["sup_name"]
    unmet_30 = ctx["unmet_by_med"].get(medicine.id, 0)

    by_day = ctx["sales_by_med"].get(medicine.id, {})
    start_d: date = ctx["start_d"]
    total_days: int = ctx["days"]
    sales90 = [(start_d + timedelta(days=i), by_day.get(start_d + timedelta(days=i), 0)) for i in range(total_days)]
    sales60 = sales90[-60:]

    sales_30 = sum(v for _, v in sales90[-30:])
    sales_90 = sum(v for _, v in sales90)
    daily_rate_30 = sales_30 / 30.0 if sales_30 > 0 else 0.0

    if sales_90 == 0:
        mover = "dead"
    elif sales_30 >= 240:
        mover = "fast"
    else:
        mover = "slow"

    effective_qty = 0 if marked_out else total_qty
    days_of_cover_row = round(effective_qty / daily_rate_30, 1) if daily_rate_30 > 0 else None

    if marked_out or total_qty == 0:
        status = "out"
    elif days_of_cover_row is not None and days_of_cover_row < lead_days + 4:
        status = "low"
    else:
        status = "in_stock"

    nearest_exp = min((b.expiry_date for b in batches if b.expiry_date is not None), default=None)

    row = {
        "medicine": {
            "id": medicine.id,
            "brand": medicine.brand_name,
            "salt": medicine.salt_composition,
            "strength": medicine.strength,
            "form": medicine.dosage_form.capitalize() if medicine.dosage_form else "Tablet",
            "manufacturer": medicine.manufacturer or "Generic Pharma",
            "category": medicine.category or "Fever & pain",
            "critical": (medicine.criticality or "NORMAL").upper() == "CRITICAL",
            "restricted": bool(medicine.restricted_substitution),
            "unitCost": float(medicine.unit_cost or 45.0),
        },
        "batches": [
            {
                "id": b.id,
                "medicineId": medicine.id,
                "batchNo": b.batch_no,
                "quantity": b.quantity,
                "expiry": (b.expiry_date or (today + timedelta(days=365))).isoformat(),
            }
            for b in batches
        ],
        "totalQty": total_qty,
        "nearestExpiry": nearest_exp.isoformat() if nearest_exp else None,
        "daysOfCover": days_of_cover_row,
        "status": status,
        "sales30": sales_30,
        "mover": mover,
        "markedOut": marked_out,
    }

    base_rate, trend, std_dev, weekday_weights = _compute_daily_and_trend(sales60)
    unmet_lift = min(0.25, unmet_30 * 0.004)
    adjusted_rate = base_rate * (0.65 + 0.35 * trend) * (1.0 + unmet_lift)

    expected = 0.0
    for i in range(1, horizon + 1):
        d = today + timedelta(days=i)
        wd_w = max(0.5, min(1.6, weekday_weights.get(d.weekday(), 1.0)))
        expected += adjusted_rate * wd_w

    expected_int = max(0, round(expected))
    margin = max(2 if expected_int > 0 else 0, round(std_dev * sqrt(horizon) * 1.15))
    lower = max(0, expected_int - margin)
    upper = expected_int + margin
    model_info: dict = {"tier": "statistical", "modelVersion": "stat_weekday_trend_v1"}

    ml_pf = ctx.get("ml_forecasts", {}).get(medicine.id)
    if ml_pf is not None and ml_pf.tier != "no_sales":
        p10, p50, p90 = ml_pf.quantiles(horizon)
        # Keep the small unmet-demand lift on top of the model (latent demand not in sales)
        lift = 1.0 + unmet_lift
        expected_int = max(0, round(p50 * lift))
        lower = max(0, round(p10 * lift))
        upper = max(expected_int, round(p90 * lift))
        adjusted_rate = (p50 * lift) / max(horizon, 1)
        model_info = ml_pf.as_dict()

    days_of_cover = round(effective_qty / adjusted_rate, 1) if adjusted_rate > 0 else None
    stock_out_in_days = (
        floor(effective_qty / adjusted_rate) if adjusted_rate > 0 and effective_qty >= 0 else None
    )
    safety = ceil(adjusted_rate * 3) if adjusted_rate > 0 else 2
    reorder_point = ceil(adjusted_rate * lead_days + safety)

    reasons: list[str] = []
    if trend > 1.08:
        pct = round((trend - 1.0) * 100)
        reasons.append(f"Sales grew {pct}% over the last 4 weeks")
    elif trend < 0.92:
        pct = round((1.0 - trend) * 100)
        reasons.append(f"Sales eased {pct}% over the last 4 weeks")
    else:
        reasons.append("Steady demand across recent weeks")

    if unmet_30 >= 3:
        reasons.append(f"{unmet_30} unmet patient searches recorded nearby in 30 days")
    if days_of_cover is not None and days_of_cover < lead_days + 2:
        reasons.append(f"Covers only {days_of_cover} days; {sup_name} lead time is {lead_days} days")
    if mover == "dead":
        reasons = ["No sales recorded in last 90 days — dead stock candidate"]

    non_zero = sum(1 for _, v in sales60 if v > 0)
    confidence = "high" if non_zero >= 40 else "medium" if non_zero >= 14 else "low"

    forecast_obj = {
        "medicineId": medicine.id,
        "horizon": horizon,
        "dailyRate": round(adjusted_rate, 2),
        "expected": expected_int,
        "lower": lower,
        "upper": upper,
        "daysOfCover": days_of_cover,
        "stockOutInDays": stock_out_in_days,
        "reorderPoint": reorder_point,
        "confidence": confidence,
        "reasons": reasons[:3],
        "updatedAt": (pharmacy.last_sync_at or datetime.now(timezone.utc)).isoformat(),
        "model": model_info,
    }
    return row, forecast_obj, sales60, weekday_weights


def compute_medicine_forecast_detail(
    db: Session,
    *,
    pharmacy: Pharmacy,
    medicine: MedicineMaster,
    horizon: int = 7,
) -> dict:
    """Compute ForecastDetail including historical + projected chart series and 30d backtest."""
    ctx = _prefetch_pharmacy_context(db, pharmacy, days=90)
    row, forecast_obj, sales, weekday_weights = _build_from_context(
        pharmacy, medicine, ctx, horizon=horizon
    )

    series: list[dict] = []
    for d, units in sales[-30:]:
        series.append({"date": d.isoformat(), "actual": units})

    today = date.today()
    rate = forecast_obj["dailyRate"]
    spread = max(1.0, (forecast_obj["upper"] - forecast_obj["lower"]) / max(horizon * 2, 1))
    for i in range(1, horizon + 1):
        d = today + timedelta(days=i)
        wd_w = max(0.5, min(1.6, weekday_weights.get(d.weekday(), 1.0)))
        f_val = max(0, round(rate * wd_w))
        low_val = max(0, round(f_val - spread))
        high_val = max(f_val, round(f_val + spread))
        series.append({"date": d.isoformat(), "forecast": f_val, "range": [low_val, high_val]})

    backtest_series: list[dict] = []
    err_model = 0.0
    err_base = 0.0
    err_cnt = 0
    history = sales[-30:]
    all_vals = [v for _, v in sales]
    offset_idx = max(0, len(sales) - len(history))

    for i, (d, actual) in enumerate(history):
        idx = offset_idx + i
        prior7 = all_vals[max(0, idx - 7) : idx]
        baseline = round(sum(prior7) / max(len(prior7), 1)) if prior7 else actual
        prior14 = all_vals[max(0, idx - 14) : idx]
        m_rate = (sum(prior14) / max(len(prior14), 1)) if prior14 else baseline
        wd_w = max(0.5, min(1.6, weekday_weights.get(d.weekday(), 1.0)))
        predicted = round(m_rate * wd_w)
        if actual > 0:
            err_model += abs(actual - predicted) / actual
            err_base += abs(actual - baseline) / actual
            err_cnt += 1
        backtest_series.append(
            {"date": d.isoformat(), "actual": actual, "predicted": predicted, "baseline": baseline}
        )

    mape = round((err_model / max(err_cnt, 1)) * 100, 1) if err_cnt else 0.0
    baseline_mape = round((err_base / max(err_cnt, 1)) * 100, 1) if err_cnt else 0.0
    if row["medicine"]["id"] in ctx.get("ml_forecasts", {}):
        ml_pf = ctx["ml_forecasts"][row["medicine"]["id"]]
        if ml_pf.xgb_wape_7d is not None and not ml_pf.fallback_used:
            mape = round(ml_pf.xgb_wape_7d * 100, 1)
        if ml_pf.ma_wape_7d is not None:
            baseline_mape = round(ml_pf.ma_wape_7d * 100, 1)

    return {
        "row": row,
        "series": series,
        "forecast": forecast_obj,
        "backtest": {
            "series": backtest_series,
            "mape": mape,
            "baselineMape": baseline_mape,
        },
    }


def compute_forecast_list(db: Session, *, pharmacy: Pharmacy, horizon: int = 7) -> list[dict]:
    ctx = _prefetch_pharmacy_context(db, pharmacy, days=90)
    out = []
    for med in ctx["meds"]:
        row, forecast_obj, _, _ = _build_from_context(pharmacy, med, ctx, horizon=horizon)
        out.append({"row": row, "forecast": forecast_obj})
    out.sort(key=lambda x: (-x["forecast"]["expected"], x["row"]["medicine"]["brand"]))
    return out


def compute_dashboard_overview(db: Session, *, pharmacy: Pharmacy) -> dict:
    """Compute Pharmacy Dashboard Overview KPIs, alerts, fast movers, forecast series, unmet & sync status."""
    today = date.today()
    settings_obj = get_settings()
    forecast_items = compute_forecast_list(db, pharmacy=pharmacy, horizon=7)

    total_items = len(forecast_items)
    in_stock = sum(1 for x in forecast_items if x["row"]["status"] == "in_stock")
    shortages = sum(1 for x in forecast_items if x["row"]["status"] in ("low", "out"))
    critical_shortages = sum(
        1
        for x in forecast_items
        if x["row"]["medicine"]["critical"] and x["row"]["status"] in ("low", "out")
    )

    exp_batches = (
        db.query(StockBatch)
        .filter(
            StockBatch.pharmacy_id == pharmacy.id,
            StockBatch.is_quarantined.is_(False),
            StockBatch.quantity > 0,
            StockBatch.expiry_date.is_not(None),
            StockBatch.expiry_date <= today + timedelta(days=60),
        )
        .all()
    )
    med_cost_by_id = {
        x["row"]["medicine"]["id"]: x["row"]["medicine"]["unitCost"] for x in forecast_items
    }
    expiry_value = round(
        sum(b.quantity * med_cost_by_id.get(b.medicine_id, 45.0) for b in exp_batches)
    )

    pending_res = int(
        db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(
                Reservation.pharmacy_id == pharmacy.id,
                Reservation.status.in_(["pending", "confirmed", "ready"]),
            )
        )
        or 0
    )

    completed_surplus_qty = int(
        db.scalar(
            select(func.coalesce(func.sum(SurplusRequest.requested_quantity), 0))
            .join(SurplusListing, SurplusRequest.listing_id == SurplusListing.id)
            .where(
                SurplusRequest.status == "completed",
                or_(
                    SurplusListing.pharmacy_id == pharmacy.id,
                    SurplusRequest.requesting_pharmacy_id == pharmacy.id,
                ),
            )
        )
        or 0
    )
    wastage_avoided_rs = completed_surplus_qty * 80

    med_obj_by_id = {x["row"]["medicine"]["id"]: x["row"]["medicine"] for x in forecast_items}
    row_by_id = {x["row"]["medicine"]["id"]: x["row"] for x in forecast_items}

    db_alerts = (
        db.query(Alert)
        .filter(Alert.pharmacy_id == pharmacy.id, Alert.status.in_(["open", "acknowledged"]))
        .order_by(Alert.created_at.desc())
        .limit(12)
        .all()
    )
    risk_score_map = {"high": 350, "medium": 220, "low": 120}
    alerts_out = []
    for a in db_alerts:
        med_dict = med_obj_by_id.get(a.medicine_id)
        if not med_dict:
            med = db.get(MedicineMaster, a.medicine_id)
            if not med:
                continue
            med_dict = {
                "id": med.id,
                "brand": med.brand_name,
                "salt": med.salt_composition,
                "strength": med.strength,
                "form": med.dosage_form.capitalize() if med.dosage_form else "Tablet",
                "manufacturer": med.manufacturer or "Generic Pharma",
                "category": med.category or "Fever & pain",
                "critical": (med.criticality or "").upper() == "CRITICAL",
                "restricted": bool(med.restricted_substitution),
            }
        is_crit = bool(med_dict["critical"])
        alerts_out.append(
            {
                "id": a.id,
                "kind": a.alert_type,
                "medicineId": a.medicine_id,
                "medicine": med_dict,
                "risk": a.risk_level,
                "critical": is_crit,
                "reason": a.reason,
                "action": "Review stock & generate reorder"
                if a.alert_type == "shortage"
                else "Discount or list surplus for nearby transfer",
                "score": risk_score_map.get(a.risk_level, 150) + (50 if is_crit else 0),
                "confidence": "high",
                "updatedAt": (a.updated_at or a.created_at).isoformat(),
                "state": "snoozed" if a.status == "acknowledged" else "open",
            }
        )

    fast_mover_rows = sorted(
        [x for x in forecast_items if x["row"]["mover"] != "dead"],
        key=lambda x: (-x["row"]["sales30"], -x["forecast"]["expected"]),
    )[:5]
    fast_movers = [x["row"]["medicine"]["brand"] for x in fast_mover_rows]

    forecast_series = []
    for d_off in range(1, 8):
        dt = today + timedelta(days=d_off)
        point: dict[str, int | str] = {"day": dt.strftime("%a")}
        for x in fast_mover_rows:
            brand = x["row"]["medicine"]["brand"]
            point[brand] = max(1, round(x["forecast"]["dailyRate"]))
        forecast_series.append(point)

    since_30 = datetime.now(timezone.utc) - timedelta(days=30)
    unmet_rows = db.execute(
        select(
            SearchEvent.medicine_id,
            func.count().label("cnt"),
        )
        .where(
            SearchEvent.area_cell == pharmacy.area_cell,
            SearchEvent.found.is_(False),
            SearchEvent.medicine_id.is_not(None),
            SearchEvent.created_at >= since_30,
        )
        .group_by(SearchEvent.medicine_id)
        .having(func.count() >= settings_obj.insights_min_search_threshold)
        .order_by(func.count().desc())
        .limit(4)
    ).all()
    unmet_out = []
    for med_id, cnt in unmet_rows:
        med_dict = med_obj_by_id.get(med_id)
        if not med_dict:
            med = db.get(MedicineMaster, med_id)
            if not med:
                continue
            med_dict = {
                "id": med.id,
                "brand": med.brand_name,
                "salt": med.salt_composition,
                "strength": med.strength,
                "form": med.dosage_form.capitalize() if med.dosage_form else "Tablet",
                "manufacturer": med.manufacturer or "Generic Pharma",
                "category": med.category or "Fever & pain",
                "critical": (med.criticality or "").upper() == "CRITICAL",
                "restricted": bool(med.restricted_substitution),
            }
        cached_row = row_by_id.get(med_id)
        med_status = cached_row["status"] if cached_row else "out"
        unmet_out.append(
            {
                "medicine": med_dict,
                "last30": int(cnt),
                "trendPct": 18,
                "status": med_status,
            }
        )

    latest_log = (
        db.query(IngestLog)
        .filter(IngestLog.pharmacy_id == pharmacy.id)
        .order_by(IngestLog.created_at.desc())
        .first()
    )
    last_sync_dt = pharmacy.last_sync_at or (
        latest_log.created_at if latest_log else datetime.now(timezone.utc)
    )
    if last_sync_dt.tzinfo is None:
        last_sync_dt = last_sync_dt.replace(tzinfo=timezone.utc)
    age_hrs = max(0.0, (datetime.now(timezone.utc) - last_sync_dt).total_seconds() / 3600.0)
    sync_status = {
        "lastSync": last_sync_dt.isoformat(),
        "nextSync": (last_sync_dt + timedelta(hours=1)).isoformat(),
        "health": "failing"
        if (latest_log and latest_log.status == "FAILED")
        else "degraded"
        if age_hrs > 24
        else "healthy",
        "confidence": "high" if age_hrs < 3 else "medium",
        "records": int(latest_log.accepted_rows or total_items) if latest_log else total_items,
    }

    return {
        "kpis": {
            "inStock": in_stock,
            "totalItems": total_items,
            "shortages": shortages,
            "criticalShortages": critical_shortages,
            "expiryBatches": len(exp_batches),
            "expiryValue": expiry_value,
            "pendingReservations": pending_res,
            "wastageAvoidedRs": wastage_avoided_rs,
        },
        "alerts": alerts_out[:5],
        "fastMovers": fast_movers,
        "forecastSeries": forecast_series,
        "unmet": unmet_out,
        "sync": sync_status,
    }


def compute_area_map(
    db: Session,
    *,
    pharmacy: Pharmacy,
    medicine_id: Optional[str] = None,
    radius_km: float = 8.0,
) -> dict:
    """Compute nearby pharmacy availability map & regional critical shortages using bulk queries."""
    lat = pharmacy.lat if pharmacy.lat is not None else 19.2403
    lng = pharmacy.lng if pharmacy.lng is not None else 73.1305
    nearby_rows = find_nearby_pharmacies(db, lat, lng, radius_km)
    critical_meds = (
        db.query(MedicineMaster).filter(MedicineMaster.criticality == "CRITICAL").limit(20).all()
    )
    crit_ids = [m.id for m in critical_meds]
    check_med_ids = list({*crit_ids, *([medicine_id] if medicine_id else [])})

    all_pids = list({pharmacy.id, *[r["id"] for r in nearby_rows]})
    pharm_objs = {
        p.id: p
        for p in db.query(Pharmacy).filter(Pharmacy.id.in_(all_pids)).all()
    }

    # Bulk stock quantities across all nearby pharmacies + relevant medicines
    today = date.today()
    stock_rows = db.execute(
        select(
            StockBatch.pharmacy_id,
            StockBatch.medicine_id,
            func.coalesce(func.sum(StockBatch.quantity), 0),
        )
        .where(
            StockBatch.pharmacy_id.in_(all_pids),
            StockBatch.medicine_id.in_(check_med_ids or ["none"]),
            StockBatch.is_quarantined.is_(False),
            or_(StockBatch.expiry_date.is_(None), StockBatch.expiry_date >= today),
        )
        .group_by(StockBatch.pharmacy_id, StockBatch.medicine_id)
    ).all()
    qty_map = {(pid, mid): int(q or 0) for pid, mid, q in stock_rows}

    surplus_rows = db.execute(
        select(SurplusListing.pharmacy_id, func.count())
        .where(
            SurplusListing.pharmacy_id.in_(all_pids),
            SurplusListing.status.in_(["available", "partially_claimed"]),
            SurplusListing.available_quantity > 0,
        )
        .group_by(SurplusListing.pharmacy_id)
    ).all()
    surplus_map = {pid: int(cnt or 0) for pid, cnt in surplus_rows}

    def _ui_status_for(pid: str, mid: str) -> str:
        q = qty_map.get((pid, mid), 0)
        if q <= 0:
            return "out"
        if q <= 8:
            return "low"
        return "in_stock"

    self_status = _ui_status_for(pharmacy.id, medicine_id) if medicine_id else None
    self_crit_out = sum(1 for cid in crit_ids if qty_map.get((pharmacy.id, cid), 0) <= 0)

    since_30 = datetime.now(timezone.utc) - timedelta(days=30)
    unmet_searches = (
        int(
            db.scalar(
                select(func.count())
                .select_from(SearchEvent)
                .where(
                    SearchEvent.medicine_id == medicine_id,
                    SearchEvent.area_cell == pharmacy.area_cell,
                    SearchEvent.found.is_(False),
                    SearchEvent.created_at >= since_30,
                )
            )
            or 0
        )
        if medicine_id
        else 0
    )

    nearby_out = []
    for row in nearby_rows:
        if row["id"] == pharmacy.id:
            continue
        p = pharm_objs.get(row["id"])
        if not p:
            continue
        status = _ui_status_for(p.id, medicine_id) if medicine_id else None
        surplus_count = surplus_map.get(p.id, 0)
        crit_out = sum(1 for cid in crit_ids if qty_map.get((p.id, cid), 0) <= 0)
        hours = p.opening_hours if isinstance(p.opening_hours, dict) else {}
        nearby_out.append(
            {
                "pharmacy": {
                    "id": p.id,
                    "name": p.name,
                    "address": p.address or "",
                    "area": p.area or p.city or "Kalyan West",
                    "lat": p.lat or 19.2403,
                    "lng": p.lng or 73.1305,
                    "phone": p.phone or "",
                    "opensAt": str(hours.get("opensAt") or hours.get("open") or "08:30"),
                    "closesAt": str(hours.get("closesAt") or hours.get("close") or "22:30"),
                    "open24h": bool(hours.get("open24h", False)),
                },
                "distanceKm": round(float(row["distance_km"]), 2),
                "status": status,
                "listings": surplus_count,
                "surplusCount": surplus_count,
                "criticalOut": crit_out,
            }
        )

    nearby_ids = [n["pharmacy"]["id"] for n in nearby_out]
    shortages = []
    for cm in critical_meds:
        out_at = sum(1 for pid in nearby_ids if qty_map.get((pid, cm.id), 0) <= 0)
        if out_at >= 3:
            shortages.append(
                {
                    "medicine": {
                        "id": cm.id,
                        "brand": cm.brand_name,
                        "salt": cm.salt_composition,
                        "strength": cm.strength,
                        "form": cm.dosage_form.capitalize() if cm.dosage_form else "Tablet",
                        "manufacturer": cm.manufacturer or "Generic Pharma",
                        "category": cm.category or "Diabetes",
                        "critical": True,
                        "restricted": bool(cm.restricted_substitution),
                    },
                    "outAt": out_at,
                }
            )
    shortages.sort(key=lambda x: -x["outAt"])

    self_hours = pharmacy.opening_hours if isinstance(pharmacy.opening_hours, dict) else {}
    return {
        "self": {
            "id": pharmacy.id,
            "name": pharmacy.name,
            "address": pharmacy.address or "",
            "area": pharmacy.area or pharmacy.city or "Kalyan West",
            "lat": pharmacy.lat or 19.2403,
            "lng": pharmacy.lng or 73.1305,
            "phone": pharmacy.phone or "",
            "opensAt": str(self_hours.get("opensAt") or self_hours.get("open") or "08:30"),
            "closesAt": str(self_hours.get("closesAt") or self_hours.get("close") or "22:30"),
            "open24h": bool(self_hours.get("open24h", False)),
        },
        "selfStatus": self_status,
        "selfCriticalOut": self_crit_out,
        "unmetSearches": unmet_searches,
        "pharmacies": nearby_out[:12],
        "nearby": nearby_out[:12],
        "shortages": shortages[:6],
    }
