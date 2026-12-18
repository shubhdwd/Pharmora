"""Smoke & integration tests verifying planted demo scenarios, invariants, privacy, and parity helpers."""

import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.config import DEMO_MANIFEST_PATH, GENERATED_DIR, MODELS_DIR, OUTPUTS_DIR, REPORTS_DIR
from ml.features import filter_unmet_demand_privacy
from ml.forecast import scale_horizon
from ml.stock_estimator import compute_confidence, estimate_stock, rank_pharmacies


def _load_json(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_outputs_exist_and_zero_nans():
    for name in [
        "forecasts.json", "alerts.json", "reorder_suggestions.json",
        "review_queue.json", "forecast_error.json",
        "substitutes_demo.json", "surplus_matches_demo.json",
    ]:
        assert (OUTPUTS_DIR / name).exists(), f"Missing output {name}"

    assert (MODELS_DIR / "m1_xgb_v1.joblib").exists()
    assert (REPORTS_DIR / "metrics_summary.json").exists()
    assert (REPORTS_DIR / "evaluation_report.md").exists()

    forecasts = _load_json(OUTPUTS_DIR / "forecasts.json")
    for r in forecasts:
        for k in ("p10", "p50", "p90"):
            v = r[k]
            assert v is not None and not math.isnan(v) and v >= 0.0
        assert r["p10"] <= r["p50"] <= r["p90"]

    reorders = _load_json(OUTPUTS_DIR / "reorder_suggestions.json")
    for r in reorders:
        q = r["recommended_qty"]
        pack = r["pack_size"]
        assert isinstance(q, int) and q >= 0
        assert q % pack == 0, f"Order qty {q} not multiple of pack_size {pack}"
        assert r["safety_stock"] >= 0 and not math.isnan(r["safety_stock"])


def test_all_m1_tiers_executed():
    forecasts = _load_json(OUTPUTS_DIR / "forecasts.json")
    tiers = {r["tier"] for r in forecasts}
    assert {"cold_start", "mid_history", "intermittent", "xgb_global"}.issubset(tiers), f"Got tiers: {tiers}"


def test_planted_shortages_trigger_high():
    manifest = _load_json(DEMO_MANIFEST_PATH)
    alerts = _load_json(OUTPUTS_DIR / "alerts.json")
    shortage_map = {
        (a["pharmacy_id"], a["medicine_id"]): a
        for a in alerts
        if a["type"] == "shortage" and a["status"] == "open"
    }
    for ps in manifest["planted_shortages"]:
        key = (ps["pharmacy_id"], ps["medicine_id"])
        assert key in shortage_map, f"Missing planted shortage alert for {key}"
        assert shortage_map[key]["severity"] == "High", f"Expected High for {key}, got {shortage_map[key]['severity']}"


def test_planted_expiry_batches_all_3_buckets():
    manifest = _load_json(DEMO_MANIFEST_PATH)
    alerts = _load_json(OUTPUTS_DIR / "alerts.json")
    exp_by_batch = {a["batch_no"]: a for a in alerts if a["type"] == "expiry" and a["status"] == "open"}
    expected_actions = {
        "lt_15_days": "return to wholesaler or discount",
        "15_to_45_days": "list as surplus",
        "45_to_90_days": "discount or push",
    }
    for eb in manifest["planted_expiry_batches"]:
        bno = eb["batch_no"]
        assert bno in exp_by_batch, f"Missing planted expiry alert for {bno}"
        assert exp_by_batch[bno]["suggested_action"] == expected_actions[eb["bucket"]]


def test_surplus_to_shortage_demo_match():
    manifest = _load_json(DEMO_MANIFEST_PATH)
    matches = _load_json(OUTPUTS_DIR / "surplus_matches_demo.json")
    pair = manifest["surplus_to_shortage_pair"]
    found = [
        m for m in matches
        if m["listing_pharmacy_id"] == pair["listing_pharmacy_id"]
        and m["target_pharmacy_id"] == pair["target_pharmacy_id"]
        and m["medicine_id"] == pair["medicine_id"]
        and m["distance_km"] <= 5.0
    ]
    assert len(found) >= 1, f"Missing surplus-to-shortage match for {pair}"


def test_demo_prescription_substitutes_and_restricted():
    subs = _load_json(OUTPUTS_DIR / "substitutes_demo.json")
    by_med = {s["source_medicine_id"]: s for s in subs}

    aug = by_med["MED013"]
    assert aug["restricted_blocked"] is False
    assert len(aug["suggested_ids"]) >= 1
    assert aug["label"] == "confirm with pharmacist"

    thy = by_med["MED069"]
    assert thy["restricted_blocked"] is True
    assert thy["suggested_ids"] == []
    assert thy["candidates"] == []


def test_privacy_threshold_suppression():
    df = pd.DataFrame([
        {"anon_id": "1", "area_cell": "C1", "medicine_id": "M1", "found": False},
        {"anon_id": "2", "area_cell": "C1", "medicine_id": "M1", "found": False},
        {"anon_id": "3", "area_cell": "C2", "medicine_id": "M1", "found": False},
        {"anon_id": "4", "area_cell": "C2", "medicine_id": "M1", "found": False},
        {"anon_id": "5", "area_cell": "C2", "medicine_id": "M1", "found": True},
    ])
    filtered = filter_unmet_demand_privacy(df, min_searches=3)
    assert len(filtered) == 1
    assert filtered.iloc[0]["area_cell"] == "C2"


def test_scale_horizon_and_parity_helpers():
    f7 = {"p10": 50.0, "p50": 70.0, "p90": 90.0}
    f30 = {"p10": 240.0, "p50": 300.0, "p90": 360.0}
    mu7, _ = scale_horizon(f7, f30, 7)
    mu30, _ = scale_horizon(f7, f30, 30)
    mu14, _ = scale_horizon(f7, f30, 14)
    assert abs(mu7 - 70.0) < 1e-6
    assert abs(mu30 - 300.0) < 1e-6
    assert 70.0 < mu14 < 300.0

    st = estimate_stock(20, 5, 3, pack_size=5)
    assert st["estimated_qty"] == 5.0
    assert st["status"] == "Low"

    c_neg = compute_confidence(1.0, sync_mode="connector", recent_neg_feedback_48h=1)
    c_pos = compute_confidence(120.0, sync_mode="connector", recent_pos_feedback_48h=1)
    assert c_neg["confidence"] < 0.45
    assert c_pos["confidence"] >= 0.90

    ranked = rank_pharmacies(
        ["M1"],
        [
            {"pharmacy_id": "A", "distance_km": 2.0, "items": {"M1": {"status": "In stock", "confidence": 0.9}}},
            {"pharmacy_id": "B", "distance_km": 1.0, "items": {"M1": {"status": "In stock", "confidence": 0.9}}},
        ],
        radius_km=5.0,
    )
    assert ranked[0]["pharmacy_id"] == "B"
