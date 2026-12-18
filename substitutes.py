"""M5: Rule-based exact salt-set + strength + form substitute recommender."""

from __future__ import annotations

import pandas as pd

from ml.config import SUBSTITUTE_DISCLAIMER, SUBSTITUTE_MAX_RADIUS_KM
from ml.stock_estimator import haversine_km


def _canonical_salt_set(salt_set: str) -> str:
    parts = [p.strip().lower() for p in str(salt_set).split("+") if p.strip()]
    return "+".join(sorted(parts))


def recommend_substitutes(
    source_medicine_id: str,
    master_drugs: pd.DataFrame,
    source_pharmacy_id: str | None = None,
    pharmacies_df: pd.DataFrame | None = None,
    stock_state: dict[tuple[str, str], dict] | None = None,
    max_radius_km: float = SUBSTITUTE_MAX_RADIUS_KM,
) -> dict:
    """Return exact same-(salt_set, strength, form) substitutes, hard-excluding restricted drugs.

    No ML guessing is used. Every output carries label="confirm with pharmacist".
    """
    matches = master_drugs[master_drugs["id"] == source_medicine_id]
    if matches.empty:
        return {
            "source_medicine_id": source_medicine_id,
            "source_brand_name": "UNKNOWN",
            "restricted_blocked": False,
            "block_reason": "medicine_not_found",
            "suggested_ids": [],
            "candidates": [],
            "label": SUBSTITUTE_DISCLAIMER,
        }

    src = matches.iloc[0]
    src_brand = str(src["brand_name"])
    is_restricted = bool(src["restricted_substitution"])

    # Hard rule: never auto-substitute restricted drugs (insulin, anti-epileptics, NTI)
    if is_restricted:
        return {
            "source_medicine_id": source_medicine_id,
            "source_brand_name": src_brand,
            "restricted_blocked": True,
            "block_reason": "restricted_substitution_no_auto_substitute",
            "suggested_ids": [],
            "candidates": [],
            "label": SUBSTITUTE_DISCLAIMER,
        }

    src_salt = _canonical_salt_set(src["salt_set"])
    src_strength = str(src["strength"]).strip().lower()
    src_form = str(src["form"]).strip().lower()

    eligible = master_drugs[
        (master_drugs["id"] != source_medicine_id)
        & (~master_drugs["restricted_substitution"].astype(bool))
        & (master_drugs["salt_set"].apply(_canonical_salt_set) == src_salt)
        & (master_drugs["strength"].astype(str).str.strip().str.lower() == src_strength)
        & (master_drugs["form"].astype(str).str.strip().str.lower() == src_form)
    ]

    if eligible.empty:
        return {
            "source_medicine_id": source_medicine_id,
            "source_brand_name": src_brand,
            "restricted_blocked": False,
            "block_reason": None,
            "suggested_ids": [],
            "candidates": [],
            "label": SUBSTITUTE_DISCLAIMER,
        }

    # If no pharmacy/stock context passed (e.g. pure rule unit test), return drug-level matches
    if pharmacies_df is None or source_pharmacy_id is None or stock_state is None:
        cands = [
            {
                "medicine_id": row["id"],
                "brand_name": row["brand_name"],
                "salt_set": row["salt_set"],
                "strength": row["strength"],
                "form": row["form"],
                "pharmacy_id": "CATALOG",
                "pharmacy_name": "Catalog Match",
                "distance_km": 0.0,
                "stock_status": "In stock",
                "confidence": 1.0,
            }
            for _, row in eligible.sort_values("unit_cost_inr").iterrows()
        ]
        return {
            "source_medicine_id": source_medicine_id,
            "source_brand_name": src_brand,
            "restricted_blocked": False,
            "block_reason": None,
            "suggested_ids": [c["medicine_id"] for c in cands],
            "candidates": cands,
            "label": SUBSTITUTE_DISCLAIMER,
        }

    src_ph_rows = pharmacies_df[pharmacies_df["id"] == source_pharmacy_id]
    if src_ph_rows.empty:
        src_lat, src_lng = None, None
    else:
        src_lat = float(src_ph_rows.iloc[0]["lat"])
        src_lng = float(src_ph_rows.iloc[0]["lng"])

    cands = []
    for _, dr in eligible.iterrows():
        mid = dr["id"]
        for _, ph in pharmacies_df.iterrows():
            pid = ph["id"]
            if src_lat is not None:
                km = haversine_km(src_lat, src_lng, float(ph["lat"]), float(ph["lng"]))
                if km > max_radius_km:
                    continue
            else:
                km = 0.0

            st_info = stock_state.get((pid, mid), {"status": "Out", "confidence": 0.0})
            if st_info.get("status", "Out") == "Out":
                continue

            cands.append({
                "medicine_id": mid,
                "brand_name": dr["brand_name"],
                "salt_set": dr["salt_set"],
                "strength": dr["strength"],
                "form": dr["form"],
                "pharmacy_id": pid,
                "pharmacy_name": ph["name"],
                "distance_km": round(km, 2),
                "stock_status": st_info["status"],
                "confidence": round(float(st_info.get("confidence", 0.0)), 4),
            })

    # Rank strictly by stock confidence desc, then distance asc (never payment)
    status_rank = {"In stock": 0, "Low": 1, "Out": 2}
    cands.sort(key=lambda c: (-c["confidence"], status_rank.get(c["stock_status"], 2), c["distance_km"]))

    # Deduplicated ordered suggested medicine IDs
    seen = set()
    suggested_ids = []
    for c in cands:
        if c["medicine_id"] not in seen:
            seen.add(c["medicine_id"])
            suggested_ids.append(c["medicine_id"])

    return {
        "source_medicine_id": source_medicine_id,
        "source_brand_name": src_brand,
        "restricted_blocked": False,
        "block_reason": None,
        "suggested_ids": suggested_ids,
        "candidates": cands[:10],
        "label": SUBSTITUTE_DISCLAIMER,
    }
