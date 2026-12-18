"""Shared parity helpers for Backend: stock estimation, confidence decay, pharmacy ranking, surplus matching."""

from __future__ import annotations

import math
from typing import Literal

from ml.config import (
    CONFIDENCE_BAND_HIGH,
    CONFIDENCE_BAND_MEDIUM,
    CONFIDENCE_NEG_FEEDBACK_MULTIPLIER,
    CONFIDENCE_POS_FEEDBACK_FLOOR,
    CONFIDENCE_TAU_CONNECTOR_HOURS,
    CONFIDENCE_TAU_MANUAL_HOURS,
    RANK_WEIGHT_CONFIDENCE,
    RANK_WEIGHT_COVERAGE,
    RANK_WEIGHT_DISTANCE,
    SURPLUS_MAX_KM,
    SURPLUS_URGENCY_HIGH,
    SURPLUS_URGENCY_MEDIUM,
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers between two lat/lng points."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return float(2 * r * math.asin(math.sqrt(a)))


def estimate_stock(
    last_qty: float,
    avg_7d_daily_sales: float,
    days_since_as_of: float,
    pack_size: int = 1,
    manual_out: bool = False,
) -> dict:
    """Estimate current stock between syncs and classify In stock / Low / Out."""
    daily = max(0.0, float(avg_7d_daily_sales))
    elapsed = max(0.0, float(days_since_as_of))
    est_qty = max(0.0, float(last_qty) - daily * elapsed)

    if manual_out or est_qty <= 0.0:
        status: Literal["In stock", "Low", "Out"] = "Out"
        est_qty = 0.0 if manual_out else est_qty
    elif est_qty < max(2.0 * daily, float(pack_size)):
        status = "Low"
    else:
        status = "In stock"

    return {
        "estimated_qty": round(est_qty, 2),
        "status": status,
    }


def compute_confidence(
    age_hours: float,
    sync_mode: Literal["connector", "manual"] = "connector",
    recent_neg_feedback_48h: int = 0,
    recent_pos_feedback_48h: int = 0,
) -> dict:
    """Exponential confidence decay with 48h crowd-feedback adjustments."""
    tau = CONFIDENCE_TAU_CONNECTOR_HOURS if sync_mode == "connector" else CONFIDENCE_TAU_MANUAL_HOURS
    age = max(0.0, float(age_hours))
    conf = math.exp(-age / tau)

    if recent_neg_feedback_48h > 0:
        conf *= CONFIDENCE_NEG_FEEDBACK_MULTIPLIER
    if recent_pos_feedback_48h > 0:
        conf = max(conf, CONFIDENCE_POS_FEEDBACK_FLOOR)

    conf = max(0.0, min(1.0, conf))
    if conf >= CONFIDENCE_BAND_HIGH:
        band: Literal["High", "Medium", "Low"] = "High"
    elif conf >= CONFIDENCE_BAND_MEDIUM:
        band = "Medium"
    else:
        band = "Low"

    return {"confidence": round(conf, 4), "band": band}


def rank_pharmacies(
    basket_items: list[str],
    pharmacy_states: list[dict],
    radius_km: float = 5.0,
) -> list[dict]:
    """Rank pharmacies by basket coverage, confidence, and proximity (never payment).

    Each item in `pharmacy_states` should include:
        pharmacy_id, pharmacy_name, distance_km, items: {med_id: {"status": ..., "confidence": ...}}
    """
    status_mult = {"In stock": 1.0, "Low": 0.5, "Out": 0.0}
    n_items = max(1, len(basket_items))
    ranked = []

    for ph in pharmacy_states:
        dist = float(ph["distance_km"])
        if dist > radius_km:
            continue
        inv = ph.get("items", {})
        avail_scores = []
        conf_scores = []
        full_count = 0

        for mid in basket_items:
            info = inv.get(mid, {"status": "Out", "confidence": 0.0})
            st = info.get("status", "Out")
            cf = float(info.get("confidence", 0.0))
            avail_scores.append(cf * status_mult.get(st, 0.0))
            conf_scores.append(cf)
            if st in ("In stock", "Low"):
                full_count += 1

        coverage = sum(avail_scores) / n_items
        mean_conf = sum(conf_scores) / n_items
        dist_score = max(0.0, 1.0 - dist / max(radius_km, 1e-6))

        score = (
            RANK_WEIGHT_COVERAGE * coverage
            + RANK_WEIGHT_CONFIDENCE * mean_conf
            + RANK_WEIGHT_DISTANCE * dist_score
        )
        ranked.append({
            "pharmacy_id": ph["pharmacy_id"],
            "pharmacy_name": ph.get("pharmacy_name", ph["pharmacy_id"]),
            "distance_km": round(dist, 2),
            "coverage": round(coverage, 4),
            "mean_confidence": round(mean_conf, 4),
            "all_items_available": full_count == len(basket_items),
            "score": round(score, 4),
        })

    # Ties broken strictly by nearer distance
    ranked.sort(key=lambda x: (-x["score"], x["distance_km"]))
    return ranked


def score_surplus_matches(
    listing: dict,
    shortage_alerts: list[dict],
    pharmacies_coords: dict[str, tuple[float, float]],
    max_km: float = SURPLUS_MAX_KM,
) -> list[dict]:
    """Score surplus listing against nearby open shortage alerts for the same medicine.

    Formula: urgency (High=3, Medium=2) * min(listed_qty, needed_qty) / needed_qty / (1 + km)
    """
    src_pid = listing["pharmacy_id"]
    mid = listing["medicine_id"]
    listed_qty = float(listing["qty"])
    batch_no = listing.get("batch_no")
    if src_pid not in pharmacies_coords or listed_qty <= 0:
        return []

    src_lat, src_lng = pharmacies_coords[src_pid]
    matches = []

    for alert in shortage_alerts:
        if alert.get("type") != "shortage" or alert.get("status", "open") != "open":
            continue
        if alert["medicine_id"] != mid:
            continue
        tgt_pid = alert["pharmacy_id"]
        if tgt_pid == src_pid or tgt_pid not in pharmacies_coords:
            continue
        sev = alert.get("severity", "Medium")
        if sev not in ("High", "Medium"):
            continue

        tgt_lat, tgt_lng = pharmacies_coords[tgt_pid]
        km = haversine_km(src_lat, src_lng, tgt_lat, tgt_lng)
        if km > max_km:
            continue

        needed_qty = max(1.0, float(alert.get("needed_qty", listed_qty)))
        urgency = SURPLUS_URGENCY_HIGH if sev == "High" else SURPLUS_URGENCY_MEDIUM
        fill_ratio = min(listed_qty, needed_qty) / needed_qty
        score = urgency * fill_ratio / (1.0 + km)

        matches.append({
            "listing_pharmacy_id": src_pid,
            "target_pharmacy_id": tgt_pid,
            "medicine_id": mid,
            "batch_no": batch_no,
            "listed_qty": int(listed_qty),
            "needed_qty": round(needed_qty, 1),
            "shortage_severity": sev,
            "distance_km": round(km, 2),
            "match_score": round(score, 4),
        })

    matches.sort(key=lambda x: (-x["match_score"], x["distance_km"]))
    return matches
