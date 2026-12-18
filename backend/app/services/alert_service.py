from datetime import date, timedelta
from typing import Iterable, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.models.alert import Alert
from app.models.base import MedicineMaster, SalesDaily, StockBatch, Supplier, utcnow
from app.schemas.alert import AlertCreate, AlertRiskLevel, AlertStatus, AlertType
from app.services.audit_service import record_audit_log


def create_alert(
    db: Session,
    *,
    pharmacy_id: str,
    payload: AlertCreate,
) -> Alert:
    """Create a shortage or expiry alert, preventing duplicate open alerts."""
    medicine = db.get(MedicineMaster, payload.medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine {payload.medicine_id} not found.")

    if payload.stock_batch_id is not None:
        batch = db.get(StockBatch, payload.stock_batch_id)
        if batch is None or batch.pharmacy_id != pharmacy_id:
            raise NotFoundError(f"Stock batch {payload.stock_batch_id} not found for pharmacy.")
        if batch.medicine_id != payload.medicine_id:
            raise AppError("Stock batch does not belong to the specified medicine.")

    existing = db.scalar(
        select(Alert).where(
            Alert.pharmacy_id == pharmacy_id,
            Alert.medicine_id == payload.medicine_id,
            Alert.alert_type == payload.alert_type.value,
            Alert.status.in_([AlertStatus.open.value, AlertStatus.acknowledged.value]),
        )
    )
    if existing is not None:
        raise ConflictError(
            f"An active {payload.alert_type.value} alert already exists for medicine {payload.medicine_id}."
        )

    alert = Alert(
        pharmacy_id=pharmacy_id,
        medicine_id=payload.medicine_id,
        stock_batch_id=payload.stock_batch_id,
        alert_type=payload.alert_type.value,
        risk_level=payload.risk_level.value,
        status=AlertStatus.open.value,
        reason=payload.reason,
    )
    db.add(alert)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            f"An active {payload.alert_type.value} alert already exists for medicine {payload.medicine_id}."
        ) from exc

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action="alert.created",
        entity_type="alert",
        entity_id=alert.id,
        details={
            "medicine_id": alert.medicine_id,
            "alert_type": alert.alert_type,
            "risk_level": alert.risk_level,
            "reason": alert.reason,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            f"An active {payload.alert_type.value} alert already exists for medicine {payload.medicine_id}."
        ) from exc
    db.refresh(alert)
    return alert


def list_alerts(
    db: Session,
    *,
    pharmacy_id: str,
    alert_type: Optional[AlertType] = None,
    risk_level: Optional[AlertRiskLevel] = None,
    status_filter: Optional[AlertStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Alert], int]:
    """List alerts for a specific pharmacy with optional filtering and pagination."""
    stmt = select(Alert).where(Alert.pharmacy_id == pharmacy_id)
    count_stmt = select(func.count()).select_from(Alert).where(Alert.pharmacy_id == pharmacy_id)

    if alert_type is not None:
        stmt = stmt.where(Alert.alert_type == alert_type.value)
        count_stmt = count_stmt.where(Alert.alert_type == alert_type.value)
    if risk_level is not None:
        stmt = stmt.where(Alert.risk_level == risk_level.value)
        count_stmt = count_stmt.where(Alert.risk_level == risk_level.value)
    if status_filter is not None:
        stmt = stmt.where(Alert.status == status_filter.value)
        count_stmt = count_stmt.where(Alert.status == status_filter.value)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(Alert.created_at.desc(), Alert.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total


def get_alert(db: Session, *, pharmacy_id: str, alert_id: str) -> Alert:
    """Retrieve a single alert owned by the authenticated pharmacy."""
    alert = db.scalar(
        select(Alert).where(Alert.id == alert_id, Alert.pharmacy_id == pharmacy_id)
    )
    if alert is None:
        raise NotFoundError(f"Alert {alert_id} not found.")
    return alert


def _transition_alert(
    db: Session,
    *,
    pharmacy_id: str,
    alert_id: str,
    target_status: AlertStatus,
    note: Optional[str] = None,
) -> Alert:
    alert = get_alert(db, pharmacy_id=pharmacy_id, alert_id=alert_id)
    previous_status = alert.status

    if previous_status in (AlertStatus.dismissed.value, AlertStatus.resolved.value):
        raise ConflictError(f"Alert {alert_id} is already {previous_status}.")

    if target_status == AlertStatus.acknowledged and previous_status == AlertStatus.acknowledged.value:
        raise ConflictError(f"Alert {alert_id} is already acknowledged.")

    now = utcnow()
    alert.status = target_status.value
    if target_status == AlertStatus.acknowledged:
        alert.acknowledged_at = now
    elif target_status == AlertStatus.dismissed:
        alert.dismissed_at = now
    elif target_status == AlertStatus.resolved:
        alert.resolved_at = now

    if note:
        alert.reason = f"{alert.reason} | {target_status.value}: {note}"

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action=f"alert.{target_status.value}",
        entity_type="alert",
        entity_id=alert.id,
        details={
            "previous_status": previous_status,
            "new_status": target_status.value,
            "note": note,
        },
    )
    db.commit()
    db.refresh(alert)
    return alert


def acknowledge_alert(
    db: Session, *, pharmacy_id: str, alert_id: str, note: Optional[str] = None
) -> Alert:
    return _transition_alert(
        db,
        pharmacy_id=pharmacy_id,
        alert_id=alert_id,
        target_status=AlertStatus.acknowledged,
        note=note,
    )


def dismiss_alert(
    db: Session, *, pharmacy_id: str, alert_id: str, note: Optional[str] = None
) -> Alert:
    return _transition_alert(
        db,
        pharmacy_id=pharmacy_id,
        alert_id=alert_id,
        target_status=AlertStatus.dismissed,
        note=note,
    )


def resolve_alert(
    db: Session, *, pharmacy_id: str, alert_id: str, note: Optional[str] = None
) -> Alert:
    return _transition_alert(
        db,
        pharmacy_id=pharmacy_id,
        alert_id=alert_id,
        target_status=AlertStatus.resolved,
        note=note,
    )


def reconcile_pharmacy_alerts(
    db: Session,
    *,
    pharmacy_id: str,
    medicine_ids: Optional[Iterable[str]] = None,
    expiry_horizon_days: int = 60,
) -> dict[str, int]:
    """Automatically create or auto-resolve shortage & expiry alerts from live stock/sales.

    Idempotent: respects the partial unique constraint on open/acknowledged alerts per
    (pharmacy_id, medicine_id, alert_type).
    """
    today = date.today()
    now = utcnow()
    scoped_ids = list({m for m in medicine_ids}) if medicine_ids is not None else None

    batch_stmt = select(StockBatch).where(
        StockBatch.pharmacy_id == pharmacy_id,
        StockBatch.is_quarantined.is_(False),
    )
    if scoped_ids is not None:
        if not scoped_ids:
            return {"created": 0, "resolved": 0}
        batch_stmt = batch_stmt.where(StockBatch.medicine_id.in_(scoped_ids))
    batches = list(db.scalars(batch_stmt).all())

    med_ids = sorted({b.medicine_id for b in batches})
    if not med_ids:
        return {"created": 0, "resolved": 0}

    sup = db.scalar(
        select(Supplier)
        .where(
            Supplier.is_active.is_(True),
            or_(Supplier.pharmacy_id == pharmacy_id, Supplier.pharmacy_id.is_(None)),
        )
        .order_by(Supplier.pharmacy_id.desc(), Supplier.lead_time_days.asc())
    )
    lead_time = int(sup.lead_time_days) if sup else 3

    since_14 = today - timedelta(days=14)
    sales_rows = db.execute(
        select(SalesDaily.medicine_id, func.coalesce(func.sum(SalesDaily.units_sold), 0))
        .where(
            SalesDaily.pharmacy_id == pharmacy_id,
            SalesDaily.medicine_id.in_(med_ids),
            SalesDaily.sale_date >= since_14,
            SalesDaily.open_flag.is_(True),
        )
        .group_by(SalesDaily.medicine_id)
    ).all()
    daily_rate_by_med = {mid: float(total or 0) / 14.0 for mid, total in sales_rows}

    active_alerts = list(
        db.scalars(
            select(Alert).where(
                Alert.pharmacy_id == pharmacy_id,
                Alert.medicine_id.in_(med_ids),
                Alert.status.in_([AlertStatus.open.value, AlertStatus.acknowledged.value]),
            )
        ).all()
    )
    active_by_key = {(a.medicine_id, a.alert_type): a for a in active_alerts}

    batches_by_med: dict[str, list[StockBatch]] = {}
    for b in batches:
        batches_by_med.setdefault(b.medicine_id, []).append(b)

    created = 0
    resolved = 0

    for mid in med_ids:
        med_batches = [b for b in batches_by_med.get(mid, []) if b.quantity > 0]
        valid_qty = sum(
            b.quantity for b in med_batches if b.expiry_date is None or b.expiry_date >= today
        )
        rate = daily_rate_by_med.get(mid, 0.0)
        days_cover = (valid_qty / rate) if rate > 0 else None

        # 1. Shortage evaluation
        shortage_risk: Optional[str] = None
        shortage_reason: Optional[str] = None
        if valid_qty <= 0 and rate > 0:
            shortage_risk = AlertRiskLevel.high.value
            shortage_reason = f"Out of stock (0 units) against {rate:.1f}/day demand."
        elif days_cover is not None and days_cover <= lead_time:
            shortage_risk = AlertRiskLevel.high.value
            shortage_reason = (
                f"Covers {days_cover:.1f} days ({valid_qty} units at {rate:.1f}/day), "
                f"below {lead_time}-day supplier lead time."
            )
        elif days_cover is not None and days_cover <= lead_time + 3:
            shortage_risk = AlertRiskLevel.medium.value
            shortage_reason = (
                f"Low cover: {days_cover:.1f} days ({valid_qty} units at {rate:.1f}/day)."
            )

        existing_shortage = active_by_key.get((mid, AlertType.shortage.value))
        if shortage_risk and shortage_reason:
            if existing_shortage is None:
                a = Alert(
                    pharmacy_id=pharmacy_id,
                    medicine_id=mid,
                    alert_type=AlertType.shortage.value,
                    risk_level=shortage_risk,
                    status=AlertStatus.open.value,
                    reason=shortage_reason,
                )
                db.add(a)
                db.flush()
                record_audit_log(
                    db,
                    pharmacy_id=pharmacy_id,
                    actor_type="SYSTEM",
                    actor_id="alert-reconciler",
                    action="alert.auto_created",
                    entity_type="alert",
                    entity_id=a.id,
                    details={"medicine_id": mid, "alert_type": "shortage", "risk_level": shortage_risk},
                )
                created += 1
            elif existing_shortage.risk_level != shortage_risk:
                existing_shortage.risk_level = shortage_risk
                existing_shortage.reason = shortage_reason
        elif existing_shortage is not None and valid_qty > 0 and (days_cover is None or days_cover > lead_time + 4):
            existing_shortage.status = AlertStatus.resolved.value
            existing_shortage.resolved_at = now
            existing_shortage.reason = f"{existing_shortage.reason} | auto-resolved after stock sync"
            resolved += 1

        # 2. Expiry evaluation (nearest active expiring batch within horizon)
        exp_candidates = [
            b
            for b in med_batches
            if b.expiry_date is not None and 0 <= (b.expiry_date - today).days <= expiry_horizon_days
        ]
        exp_candidates.sort(key=lambda b: b.expiry_date)  # type: ignore[arg-type]
        existing_expiry = active_by_key.get((mid, AlertType.expiry.value))

        if exp_candidates:
            nearest = exp_candidates[0]
            days_left = (nearest.expiry_date - today).days  # type: ignore[operator]
            exp_risk = AlertRiskLevel.high.value if days_left <= 30 else AlertRiskLevel.medium.value
            exp_reason = (
                f"Batch {nearest.batch_no} ({nearest.quantity} units) expires in {days_left} days "
                f"({nearest.expiry_date.isoformat()})."  # type: ignore[union-attr]
            )
            if existing_expiry is None:
                a = Alert(
                    pharmacy_id=pharmacy_id,
                    medicine_id=mid,
                    stock_batch_id=nearest.id,
                    alert_type=AlertType.expiry.value,
                    risk_level=exp_risk,
                    status=AlertStatus.open.value,
                    reason=exp_reason,
                )
                db.add(a)
                db.flush()
                record_audit_log(
                    db,
                    pharmacy_id=pharmacy_id,
                    actor_type="SYSTEM",
                    actor_id="alert-reconciler",
                    action="alert.auto_created",
                    entity_type="alert",
                    entity_id=a.id,
                    details={"medicine_id": mid, "alert_type": "expiry", "batch_no": nearest.batch_no},
                )
                created += 1
            elif existing_expiry.risk_level != exp_risk:
                existing_expiry.risk_level = exp_risk
                existing_expiry.reason = exp_reason
        elif existing_expiry is not None:
            existing_expiry.status = AlertStatus.resolved.value
            existing_expiry.resolved_at = now
            existing_expiry.reason = f"{existing_expiry.reason} | auto-resolved: no near-expiry batch"
            resolved += 1

    if created or resolved:
        db.commit()
    return {"created": created, "resolved": resolved}
