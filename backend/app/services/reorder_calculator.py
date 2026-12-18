from dataclasses import dataclass
from datetime import date, timedelta
import math
from typing import Optional, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import SalesDaily


class DemandEstimateProvider(Protocol):
    """Interface for demand estimation so ML forecasting can replace rule-based estimates."""

    def estimate_daily_demand(
        self,
        db: Session,
        *,
        pharmacy_id: str,
        medicine_id: str,
        override_daily_demand: Optional[float] = None,
    ) -> tuple[float, str]:
        """Return (daily_demand_estimate, source_description)."""


class RuleBasedDemandEstimator:
    """Temporary rule-based daily demand estimator using recent sales_daily average."""

    def __init__(self, lookback_days: int = 30, fallback_daily_demand: float = 1.0) -> None:
        self.lookback_days = lookback_days
        self.fallback_daily_demand = fallback_daily_demand

    def estimate_daily_demand(
        self,
        db: Session,
        *,
        pharmacy_id: str,
        medicine_id: str,
        override_daily_demand: Optional[float] = None,
    ) -> tuple[float, str]:
        if override_daily_demand is not None:
            return float(override_daily_demand), "explicit daily demand input"

        since_date = date.today() - timedelta(days=self.lookback_days)
        total_sold = db.scalar(
            select(func.coalesce(func.sum(SalesDaily.units_sold), 0)).where(
                SalesDaily.pharmacy_id == pharmacy_id,
                SalesDaily.medicine_id == medicine_id,
                SalesDaily.sale_date >= since_date,
            )
        )
        if total_sold and total_sold > 0:
            avg_daily = round(float(total_sold) / self.lookback_days, 2)
            return avg_daily, f"{self.lookback_days}-day sales average"

        return self.fallback_daily_demand, "default baseline demand (no recent sales)"


@dataclass(frozen=True)
class ReorderCalculationResult:
    daily_demand_estimate: float
    demand_during_lead_time: int
    demand_during_lead_and_review: int
    safety_stock: int
    reorder_point: int
    order_up_to_level: int
    raw_suggested_quantity: int
    suggested_quantity: int
    explanation: str


def calculate_reorder_plan(
    *,
    available_stock: int,
    pending_orders: int,
    daily_demand_estimate: float,
    lead_time_days: int,
    review_period_days: int,
    safety_stock: Optional[int],
    moq: int,
    pack_size: int,
    demand_source: str = "rule-based estimate",
) -> ReorderCalculationResult:
    """Pure rule-based reorder calculation with MOQ and pack-size rounding."""
    safe_pack_size = max(1, pack_size)
    safe_moq = max(1, moq)
    safe_lead_time = max(0, lead_time_days)
    safe_review_period = max(0, review_period_days)
    safe_demand = max(0.0, daily_demand_estimate)

    demand_during_lead_time = math.ceil(safe_demand * safe_lead_time)
    demand_during_lead_and_review = math.ceil(
        safe_demand * (safe_lead_time + safe_review_period)
    )
    computed_safety_stock = (
        max(0, safety_stock)
        if safety_stock is not None
        else math.ceil(demand_during_lead_time * 0.25)
    )

    reorder_point = demand_during_lead_time + computed_safety_stock
    order_up_to_level = demand_during_lead_and_review + computed_safety_stock

    raw_suggested = max(0, order_up_to_level - available_stock - pending_orders)

    if raw_suggested == 0:
        final_qty = 0
        rounding_note = "Current and pending stock already meet or exceed order-up-to level."
    else:
        target_min = max(raw_suggested, safe_moq)
        final_qty = math.ceil(target_min / safe_pack_size) * safe_pack_size
        rounding_note = (
            f"Rounded raw need ({raw_suggested}) using MOQ={safe_moq} and "
            f"pack_size={safe_pack_size} -> {final_qty}."
        )

    explanation = (
        f"Demand={safe_demand}/day ({demand_source}); "
        f"LeadTime={safe_lead_time}d, ReviewPeriod={safe_review_period}d, "
        f"SafetyStock={computed_safety_stock}; "
        f"ReorderPoint={reorder_point}, OrderUpTo={order_up_to_level}; "
        f"Available={available_stock}, Pending={pending_orders}. {rounding_note}"
    )

    return ReorderCalculationResult(
        daily_demand_estimate=safe_demand,
        demand_during_lead_time=demand_during_lead_time,
        demand_during_lead_and_review=demand_during_lead_and_review,
        safety_stock=computed_safety_stock,
        reorder_point=reorder_point,
        order_up_to_level=order_up_to_level,
        raw_suggested_quantity=raw_suggested,
        suggested_quantity=final_qty,
        explanation=explanation,
    )
