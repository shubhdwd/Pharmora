"""M3: FEFO batch depletion simulation and expiry risk alerts."""

from __future__ import annotations

import uuid
from datetime import date

import pandas as pd

from ml.config import (
    EXPIRY_MAX_DAYS,
    EXPIRY_MIN_AT_RISK_FRACTION,
    EXPIRY_MIN_AT_RISK_UNITS,
    EXPIRY_SURPLUS_DAYS,
    EXPIRY_URGENT_DAYS,
)
from ml.explain import explain_expiry


def _suggested_action(days_left: int) -> str:
    if days_left < EXPIRY_URGENT_DAYS:
        return "return to wholesaler or discount"
    if days_left <= EXPIRY_SURPLUS_DAYS:
        return "list as surplus"
    return "discount or push"


def _simulate_fefo_for_rate(batches: list[dict], daily_rate: float, as_of: date) -> dict[str, float]:
    """Allocate forecast daily sales rate to earliest-expiring batch first (FEFO)."""
    # Track cumulative days consumed before each batch starts selling
    sorted_b = sorted(batches, key=lambda b: (b["expiry_date"], b["batch_no"]))
    rate = max(0.0, float(daily_rate))
    cum_days_used = 0.0
    at_risk_map: dict[str, float] = {}

    for b in sorted_b:
        bno = str(b["batch_no"])
        qty = max(0.0, float(b["qty"]))
        days_left = max(0, (b["expiry_date"] - as_of).days)

        if rate <= 1e-6:
            at_risk_map[bno] = qty
            continue

        remaining_sell_window = max(0.0, float(days_left) - cum_days_used)
        sellable_units = min(qty, remaining_sell_window * rate)
        at_risk = max(0.0, qty - sellable_units)
        at_risk_map[bno] = round(at_risk, 2)
        cum_days_used += sellable_units / rate

    return at_risk_map


def evaluate_expiry_alerts(
    batches_df: pd.DataFrame,
    forecast_30d_map: dict[tuple[str, str], dict],
    as_of_date: date | str = "2026-12-18",
) -> list[dict]:
    """Evaluate FEFO expiry risk across all batches for P10, P50, P90 rates.

    Alert trigger (using P50):
    at_risk_units >= max(5, 0.20 * batch_qty) AND days_to_expiry <= 90
    """
    as_of = as_of_date if isinstance(as_of_date, date) else date.fromisoformat(str(as_of_date))
    as_of_str = as_of.isoformat()

    df = batches_df.copy()
    df["expiry_dt"] = pd.to_datetime(df["expiry_date"]).dt.date

    alerts: list[dict] = []
    for (pid, mid), grp in df.groupby(["pharmacy_id", "medicine_id"]):
        f30 = forecast_30d_map.get((pid, mid), {"p10": 0.0, "p50": 0.0, "p90": 0.0})
        # High demand (P90) -> lower at-risk units; low demand (P10) -> higher at-risk units
        rate_p10 = float(f30["p10"]) / 30.0
        rate_p50 = float(f30["p50"]) / 30.0
        rate_p90 = float(f30["p90"]) / 30.0

        batch_list = [
            {"batch_no": r["batch_no"], "qty": float(r["qty"]), "expiry_date": r["expiry_dt"]}
            for _, r in grp.iterrows()
            if float(r["qty"]) > 0
        ]
        if not batch_list:
            continue

        risk_high = _simulate_fefo_for_rate(batch_list, rate_p10, as_of)  # conservative/high risk
        risk_mid = _simulate_fefo_for_rate(batch_list, rate_p50, as_of)
        risk_low = _simulate_fefo_for_rate(batch_list, rate_p90, as_of)   # optimistic/low risk

        for b in batch_list:
            bno = str(b["batch_no"])
            qty = float(b["qty"])
            days_left = (b["expiry_date"] - as_of).days
            at_risk_p50 = risk_mid[bno]

            thresh = max(EXPIRY_MIN_AT_RISK_UNITS, EXPIRY_MIN_AT_RISK_FRACTION * qty)
            if days_left <= EXPIRY_MAX_DAYS and at_risk_p50 >= thresh:
                action = _suggested_action(days_left)
                severity = "High" if days_left < EXPIRY_URGENT_DAYS else (
                    "Medium" if days_left <= EXPIRY_SURPLUS_DAYS else "Low"
                )
                alert_id = f"ALT-E-{uuid.uuid5(uuid.NAMESPACE_DNS, f'{pid}:{mid}:{bno}:expiry').hex[:8].upper()}"
                alerts.append({
                    "id": alert_id,
                    "pharmacy_id": pid,
                    "medicine_id": mid,
                    "type": "expiry",
                    "batch_no": bno,
                    "severity": severity,
                    "status": "open",
                    "as_of_date": as_of_str,
                    "days_to_stockout": None,
                    "risk_score": round(min(1.0, at_risk_p50 / max(qty, 1.0)), 4),
                    "days_to_expiry": int(days_left),
                    "at_risk_units_p10": round(risk_low[bno], 2),
                    "at_risk_units_p50": round(at_risk_p50, 2),
                    "at_risk_units_p90": round(risk_high[bno], 2),
                    "suggested_action": action,
                    "reason_text": explain_expiry(bno, at_risk_p50, days_left, action),
                })

    return alerts
