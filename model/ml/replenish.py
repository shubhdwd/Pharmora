"""M4: Reorder optimiser with safety stock, pack rounding, MOQ, and shelf-life cap."""

from __future__ import annotations

import math
from datetime import date, timedelta

from ml.config import (
    SERVICE_LEVEL_Z_CRITICAL,
    SERVICE_LEVEL_Z_STANDARD,
    SHELF_LIFE_CAP_FRACTION,
)
from ml.explain import explain_reorder
from ml.forecast import scale_horizon


def compute_reorder(
    pharmacy_id: str,
    medicine_id: str,
    current_stock: float,
    pending_qty: int,
    forecast_7d: dict,
    forecast_30d: dict,
    lead_time_days: int,
    review_period_days: int,
    pack_size: int,
    moq: int,
    default_shelf_life_days: int,
    criticality: bool = False,
    recent_error_sigma_l: float = 0.0,
    days_to_stockout: float | None = None,
    as_of_date: date | str = "2026-12-18",
) -> dict:
    """Compute safety stock, ROP, order-up-to, capped & pack-rounded reorder quantity Q."""
    as_of = as_of_date if isinstance(as_of_date, date) else date.fromisoformat(str(as_of_date))
    z = SERVICE_LEVEL_Z_CRITICAL if criticality else SERVICE_LEVEL_Z_STANDARD

    l_days = max(1, int(lead_time_days))
    r_days = max(1, int(review_period_days))
    pack = max(1, int(pack_size))
    min_order = max(1, int(moq))

    mu_l, q_sigma_l = scale_horizon(forecast_7d, forecast_30d, float(l_days))
    sigma_l = max(q_sigma_l, max(0.0, float(recent_error_sigma_l)))

    safety_stock = z * sigma_l
    rop = mu_l + safety_stock

    mu_lr, _ = scale_horizon(forecast_7d, forecast_30d, float(l_days + r_days))
    order_up_to = mu_lr + safety_stock

    raw_q = max(0.0, order_up_to - float(current_stock) - float(pending_qty))

    shelf_life_capped = False
    if raw_q <= 0.0:
        rec_q = 0
    else:
        # Round UP to nearest pack_size multiple
        rec_q = int(math.ceil(raw_q / pack) * pack)
        # Enforce MOQ when ordering
        if rec_q < min_order:
            rec_q = int(math.ceil(min_order / pack) * pack)

        # Shelf-life cap: do not exceed expected sales within 0.80 * default_shelf_life_days
        max_horizon = max(1.0, SHELF_LIFE_CAP_FRACTION * float(default_shelf_life_days))
        max_sellable, _ = scale_horizon(forecast_7d, forecast_30d, max_horizon)
        if rec_q > max_sellable and max_sellable >= 0:
            cap_q = int(math.floor(max_sellable / pack) * pack)
            rec_q = max(0, cap_q)
            shelf_life_capped = True

    order_by_str = None
    if rec_q > 0:
        if days_to_stockout is not None and days_to_stockout < 999:
            slack_days = max(0, int(math.floor(days_to_stockout - l_days)))
            order_by_str = (as_of + timedelta(days=slack_days)).isoformat()
        else:
            order_by_str = as_of.isoformat()

    reason = explain_reorder(
        recommended_qty=rec_q,
        current_stock=float(current_stock),
        pending_qty=int(pending_qty),
        rop=rop,
        lead_time_days=l_days,
        pack_size=pack,
        shelf_life_capped=shelf_life_capped,
    )

    return {
        "pharmacy_id": pharmacy_id,
        "medicine_id": medicine_id,
        "as_of_date": as_of.isoformat(),
        "current_stock": round(float(current_stock), 2),
        "pending_qty": int(pending_qty),
        "lead_time_days": l_days,
        "review_period_days": r_days,
        "pack_size": pack,
        "moq": min_order,
        "mu_l": round(mu_l, 2),
        "sigma_l": round(sigma_l, 2),
        "safety_stock": round(safety_stock, 2),
        "reorder_point": round(rop, 2),
        "order_up_to": round(order_up_to, 2),
        "recommended_qty": int(rec_q),
        "order_by_date": order_by_str,
        "shelf_life_capped": shelf_life_capped,
        "accepted": False,
        "reason_text": reason,
    }
