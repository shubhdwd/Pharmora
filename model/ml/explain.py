"""Plain-word explanation templates and XGBoost built-in feature importance formatting."""

from __future__ import annotations


def explain_shortage(
    p50_7d: float,
    current_stock: float,
    pending_qty: int,
    lead_time_days: int,
    days_to_stockout: float,
    criticality: bool = False,
) -> str:
    crit_note = " (critical medicine +2d buffer)" if criticality else ""
    pending_note = f", {pending_qty} on order" if pending_qty > 0 else ""
    if days_to_stockout >= 999:
        return f"Predicted demand ~{p50_7d:.0f} units in 7 days, stock {current_stock:.0f}{pending_note}."
    return (
        f"Predicted demand {p50_7d:.0f} units in 7 days, stock {current_stock:.0f}"
        f"{pending_note}, supplier delivery takes {lead_time_days} days{crit_note} "
        f"(est. stockout in {days_to_stockout:.1f} days)."
    )


def explain_expiry(
    batch_no: str,
    at_risk_p50: float,
    days_to_expiry: int,
    action: str,
) -> str:
    return (
        f"Batch {batch_no}: ~{at_risk_p50:.0f} units at risk of expiring in "
        f"{days_to_expiry} days — suggested action: {action}."
    )


def explain_reorder(
    recommended_qty: int,
    current_stock: float,
    pending_qty: int,
    rop: float,
    lead_time_days: int,
    pack_size: int,
    shelf_life_capped: bool = False,
) -> str:
    if recommended_qty <= 0:
        return (
            f"No order needed: stock {current_stock:.0f} + pending {pending_qty} "
            f"covers reorder point {rop:.0f} ({lead_time_days}d lead time)."
        )
    cap_note = " (capped by shelf-life rule)" if shelf_life_capped else ""
    return (
        f"Order {recommended_qty} units (multiples of pack {pack_size}){cap_note}: "
        f"stock {current_stock:.0f} + pending {pending_qty} vs reorder point {rop:.0f} "
        f"({lead_time_days}d lead time)."
    )


def format_top_importances(importances: dict[str, float], top_n: int = 10) -> list[dict]:
    """Return top-N normalized XGBoost feature importances."""
    total = sum(max(0.0, v) for v in importances.values()) or 1.0
    ranked = sorted(importances.items(), key=lambda x: x[1], reverse=True)[:top_n]
    return [
        {"feature": k, "importance": round(float(v) / total, 4)}
        for k, v in ranked
    ]
