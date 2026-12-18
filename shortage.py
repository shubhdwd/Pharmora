"""M2: Shortage prediction engine with horizon scaling, critical buffer, and alert deduplication."""

from __future__ import annotations

import uuid
from datetime import date

from scipy.stats import norm

from ml.config import (
    CRITICAL_BUFFER_DAYS,
    SHORTAGE_MEDIUM_EXTRA_DAYS,
    SHORTAGE_ZERO_DEMAND_CAP_DAYS,
)
from ml.explain import explain_shortage
from ml.forecast import scale_horizon


def compute_days_to_stockout(current_stock: float, forecast_7d: dict, forecast_30d: dict) -> float:
    """Walk cumulative P50 demand curve day-by-day up to 90 days to find days_to_stockout."""
    stock = max(0.0, float(current_stock))
    if stock <= 0.0:
        return 0.0

    # Quick check for zero / near-zero demand
    mu_30, _ = scale_horizon(forecast_7d, forecast_30d, 30.0)
    if mu_30 <= 0.05:
        return SHORTAGE_ZERO_DEMAND_CAP_DAYS

    prev_mu = 0.0
    for day in range(1, 91):
        mu_d, _ = scale_horizon(forecast_7d, forecast_30d, float(day))
        daily_inc = max(0.0, mu_d - prev_mu)
        if mu_d >= stock:
            if daily_inc <= 1e-6:
                return float(day)
            frac = (stock - prev_mu) / daily_inc
            return round(max(0.0, (day - 1) + frac), 2)
        prev_mu = mu_d

    return SHORTAGE_ZERO_DEMAND_CAP_DAYS


def evaluate_shortage(
    pharmacy_id: str,
    medicine_id: str,
    current_stock: float,
    pending_qty_within_l: int,
    forecast_7d: dict,
    forecast_30d: dict,
    lead_time_days: int,
    criticality: bool = False,
    as_of_date: date | str = "2026-12-18",
) -> dict:
    """Compute M2 shortage risk probability, days_to_stockout, and severity level."""
    as_of_str = as_of_date.isoformat() if isinstance(as_of_date, date) else str(as_of_date)
    effective_l = int(lead_time_days) + (CRITICAL_BUFFER_DAYS if criticality else 0)

    mu_l, sigma_l = scale_horizon(forecast_7d, forecast_30d, float(effective_l))
    total_supply = max(0.0, float(current_stock)) + max(0, int(pending_qty_within_l))
    days_out = compute_days_to_stockout(current_stock, forecast_7d, forecast_30d)

    # Stockout probability P(D_L > S) = 1 - Phi((S - mu_L) / sigma_L)
    if mu_l <= 1e-6:
        risk_score = 0.0 if total_supply > 0 else 1.0
    else:
        z = (total_supply - mu_l) / max(sigma_l, 1e-6)
        risk_score = float(1.0 - norm.cdf(z))
    risk_score = round(max(0.0, min(1.0, risk_score)), 4)

    # P90 demand over effective lead time
    p90_l = mu_l + 1.28 * sigma_l

    if days_out <= effective_l:
        severity = "High"
    elif (p90_l >= total_supply) or (days_out <= effective_l + SHORTAGE_MEDIUM_EXTRA_DAYS):
        severity = "Medium"
    else:
        severity = "Low"

    needed_qty = max(0.0, round(mu_l + 1.28 * sigma_l - total_supply, 1))
    reason = explain_shortage(
        p50_7d=float(forecast_7d["p50"]),
        current_stock=float(current_stock),
        pending_qty=int(pending_qty_within_l),
        lead_time_days=int(lead_time_days),
        days_to_stockout=days_out,
        criticality=criticality,
    )

    return {
        "pharmacy_id": pharmacy_id,
        "medicine_id": medicine_id,
        "as_of_date": as_of_str,
        "current_stock": round(float(current_stock), 2),
        "pending_qty_within_l": int(pending_qty_within_l),
        "lead_time_days": int(lead_time_days),
        "effective_lead_time_days": effective_l,
        "days_to_stockout": days_out,
        "risk_score": risk_score,
        "severity": severity,
        "needed_qty": needed_qty,
        "reason_text": reason,
    }


def reconcile_shortage_alerts(
    evaluations: list[dict],
    existing_open_alerts: list[dict] | None = None,
) -> list[dict]:
    """Emit deduplicated open shortage alerts (High/Medium) and auto-resolve cleared ones.

    Uniqueness key: (pharmacy_id, medicine_id, type="shortage", batch_no=None)
    """
    existing_map: dict[tuple[str, str], dict] = {}
    if existing_open_alerts:
        for a in existing_open_alerts:
            if a.get("type") == "shortage" and a.get("status") == "open":
                existing_map[(a["pharmacy_id"], a["medicine_id"])] = a

    alerts: list[dict] = []
    seen_keys: set[tuple[str, str]] = set()

    for ev in evaluations:
        key = (ev["pharmacy_id"], ev["medicine_id"])
        seen_keys.add(key)
        sev = ev["severity"]
        prev = existing_map.get(key)

        if sev in ("High", "Medium"):
            alert_id = prev["id"] if prev else f"ALT-S-{uuid.uuid5(uuid.NAMESPACE_DNS, f'{key[0]}:{key[1]}:shortage').hex[:8].upper()}"
            alerts.append({
                "id": alert_id,
                "pharmacy_id": ev["pharmacy_id"],
                "medicine_id": ev["medicine_id"],
                "type": "shortage",
                "batch_no": None,
                "severity": sev,
                "status": "open",
                "as_of_date": ev["as_of_date"],
                "days_to_stockout": ev["days_to_stockout"],
                "risk_score": ev["risk_score"],
                "needed_qty": ev["needed_qty"],
                "days_to_expiry": None,
                "at_risk_units_p10": None,
                "at_risk_units_p50": None,
                "at_risk_units_p90": None,
                "suggested_action": "reorder or request surplus transfer",
                "reason_text": ev["reason_text"],
            })
        elif prev is not None:
            resolved = dict(prev)
            resolved["status"] = "resolved"
            resolved["severity"] = "Low"
            resolved["as_of_date"] = ev["as_of_date"]
            resolved["reason_text"] = f"Resolved: {ev['reason_text']}"
            alerts.append(resolved)

    return alerts
