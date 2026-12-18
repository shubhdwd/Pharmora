from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.base import MedicineMaster, Supplier, utcnow
from app.models.reorder import ReorderSuggestion
from app.schemas.reorder import ReorderGenerateRequest, ReorderStatus
from app.services.audit_service import record_audit_log
from app.services.inventory_service import get_pharmacy_free_stock
from app.services.reorder_calculator import (
    DemandEstimateProvider,
    RuleBasedDemandEstimator,
    calculate_reorder_plan,
)


def generate_reorder_suggestion(
    db: Session,
    *,
    pharmacy_id: str,
    payload: ReorderGenerateRequest,
    demand_provider: Optional[DemandEstimateProvider] = None,
) -> ReorderSuggestion:
    """Generate a rule-based reorder suggestion without placing any purchase order."""
    medicine = db.get(MedicineMaster, payload.medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine {payload.medicine_id} not found.")

    supplier: Optional[Supplier] = None
    if payload.supplier_id is not None:
        supplier = db.get(Supplier, payload.supplier_id)
        if supplier is None or not supplier.is_active:
            raise NotFoundError(f"Supplier {payload.supplier_id} not found.")
        if supplier.pharmacy_id is not None and supplier.pharmacy_id != pharmacy_id:
            raise NotFoundError(f"Supplier {payload.supplier_id} not found.")
    else:
        supplier = db.scalar(
            select(Supplier)
            .where(
                Supplier.is_active.is_(True),
                or_(Supplier.pharmacy_id == pharmacy_id, Supplier.pharmacy_id.is_(None)),
            )
            .order_by(Supplier.pharmacy_id.desc())
        )

    available_stock = get_pharmacy_free_stock(
        db, pharmacy_id=pharmacy_id, medicine_id=payload.medicine_id
    )
    pending_orders = 0

    lead_time_days = (
        payload.lead_time_days
        if payload.lead_time_days is not None
        else (supplier.lead_time_days if supplier else 3)
    )
    moq = (
        payload.moq
        if payload.moq is not None
        else (supplier.min_order_quantity if supplier else 1)
    )
    pack_size = medicine.pack_size_int

    estimator = demand_provider or RuleBasedDemandEstimator()
    daily_demand, demand_source = estimator.estimate_daily_demand(
        db,
        pharmacy_id=pharmacy_id,
        medicine_id=payload.medicine_id,
        override_daily_demand=payload.daily_demand_estimate,
    )

    plan = calculate_reorder_plan(
        available_stock=available_stock,
        pending_orders=pending_orders,
        daily_demand_estimate=daily_demand,
        lead_time_days=lead_time_days,
        review_period_days=payload.review_period_days,
        safety_stock=payload.safety_stock,
        moq=moq,
        pack_size=pack_size,
        demand_source=demand_source,
    )

    suggestion = ReorderSuggestion(
        pharmacy_id=pharmacy_id,
        medicine_id=payload.medicine_id,
        supplier_id=supplier.id if supplier else None,
        available_stock=available_stock,
        pending_orders=pending_orders,
        daily_demand_estimate=plan.daily_demand_estimate,
        lead_time_days=lead_time_days,
        review_period_days=payload.review_period_days,
        safety_stock=plan.safety_stock,
        reorder_point=plan.reorder_point,
        order_up_to_level=plan.order_up_to_level,
        moq=moq,
        pack_size=pack_size,
        suggested_quantity=plan.suggested_quantity,
        status=ReorderStatus.pending.value,
        explanation=plan.explanation,
    )
    db.add(suggestion)
    db.flush()

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action="reorder.generated",
        entity_type="reorder_suggestion",
        entity_id=suggestion.id,
        details={
            "medicine_id": suggestion.medicine_id,
            "suggested_quantity": suggestion.suggested_quantity,
            "reorder_point": suggestion.reorder_point,
            "order_up_to_level": suggestion.order_up_to_level,
        },
    )
    db.commit()
    db.refresh(suggestion)
    return suggestion


def list_reorder_suggestions(
    db: Session,
    *,
    pharmacy_id: str,
    status_filter: Optional[ReorderStatus] = None,
    medicine_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[ReorderSuggestion], int]:
    stmt = select(ReorderSuggestion).where(ReorderSuggestion.pharmacy_id == pharmacy_id)
    count_stmt = (
        select(func.count())
        .select_from(ReorderSuggestion)
        .where(ReorderSuggestion.pharmacy_id == pharmacy_id)
    )
    if status_filter is not None:
        stmt = stmt.where(ReorderSuggestion.status == status_filter.value)
        count_stmt = count_stmt.where(ReorderSuggestion.status == status_filter.value)
    if medicine_id is not None:
        stmt = stmt.where(ReorderSuggestion.medicine_id == medicine_id)
        count_stmt = count_stmt.where(ReorderSuggestion.medicine_id == medicine_id)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(ReorderSuggestion.created_at.desc(), ReorderSuggestion.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total


def get_reorder_suggestion(
    db: Session, *, pharmacy_id: str, suggestion_id: str
) -> ReorderSuggestion:
    suggestion = db.scalar(
        select(ReorderSuggestion).where(
            ReorderSuggestion.id == suggestion_id,
            ReorderSuggestion.pharmacy_id == pharmacy_id,
        )
    )
    if suggestion is None:
        raise NotFoundError(f"Reorder suggestion {suggestion_id} not found.")
    return suggestion


def _decide_reorder(
    db: Session,
    *,
    pharmacy_id: str,
    suggestion_id: str,
    target_status: ReorderStatus,
    note: Optional[str] = None,
) -> ReorderSuggestion:
    suggestion = get_reorder_suggestion(
        db, pharmacy_id=pharmacy_id, suggestion_id=suggestion_id
    )
    if suggestion.status != ReorderStatus.pending.value:
        raise ConflictError(
            f"Reorder suggestion {suggestion_id} has already been {suggestion.status}."
        )

    suggestion.status = target_status.value
    suggestion.decision_note = note
    suggestion.decided_at = utcnow()

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action=f"reorder.{target_status.value}",
        entity_type="reorder_suggestion",
        entity_id=suggestion.id,
        details={
            "medicine_id": suggestion.medicine_id,
            "suggested_quantity": suggestion.suggested_quantity,
            "note": note,
        },
    )
    db.commit()
    db.refresh(suggestion)
    return suggestion


def accept_reorder_suggestion(
    db: Session, *, pharmacy_id: str, suggestion_id: str, note: Optional[str] = None
) -> ReorderSuggestion:
    return _decide_reorder(
        db,
        pharmacy_id=pharmacy_id,
        suggestion_id=suggestion_id,
        target_status=ReorderStatus.accepted,
        note=note,
    )


def reject_reorder_suggestion(
    db: Session, *, pharmacy_id: str, suggestion_id: str, note: Optional[str] = None
) -> ReorderSuggestion:
    return _decide_reorder(
        db,
        pharmacy_id=pharmacy_id,
        suggestion_id=suggestion_id,
        target_status=ReorderStatus.rejected,
        note=note,
    )
