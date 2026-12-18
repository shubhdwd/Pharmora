from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.models.base import MedicineMaster, Pharmacy, utcnow
from app.models.reservation import Reservation
from app.schemas.reservation import ReservationCreate, ReservationStatus
from app.services.audit_service import record_audit_log
from app.services.inventory_service import get_active_batches, get_pharmacy_free_stock
from app.services.ledger_service import record_stock_transaction


def create_reservation(db: Session, *, payload: ReservationCreate) -> Reservation:
    pharmacy = db.get(Pharmacy, payload.pharmacy_id)
    if pharmacy is None or not pharmacy.is_active:
        raise NotFoundError(f"Pharmacy {payload.pharmacy_id} not found.")

    primary_med_id = payload.medicine_id or (payload.items[0].medicine_id if payload.items else "")
    medicine = db.get(MedicineMaster, primary_med_id)
    if medicine is None:
        raise NotFoundError(f"Medicine {primary_med_id} not found.")

    items_list = (
        [i.model_dump() for i in payload.items]
        if payload.items
        else [{"medicine_id": medicine.id, "name": medicine.brand_name, "qty": payload.quantity}]
    )

    for entry in items_list:
        mid = entry["medicine_id"]
        req_qty = max(1, int(entry.get("qty") or 1))
        m = db.get(MedicineMaster, mid)
        if m is None:
            raise NotFoundError(f"Medicine {mid} not found.")
        if not entry.get("name"):
            entry["name"] = m.brand_name
        available = get_pharmacy_free_stock(db, pharmacy_id=payload.pharmacy_id, medicine_id=mid)
        if req_qty > available:
            raise ConflictError(
                f"Requested quantity ({req_qty}) exceeds available stock ({available})."
            )

    primary_qty = payload.quantity if not payload.items else max(1, int(items_list[0]["qty"]))
    patient_code = payload.patient_code
    if not patient_code:
        suffix = "".join(ch for ch in payload.anonymous_patient_id if ch.isdigit())[-4:] or "4800"
        patient_code = f"Patient #{suffix}"

    reservation = Reservation(
        pharmacy_id=payload.pharmacy_id,
        medicine_id=medicine.id,
        anonymous_patient_id=payload.anonymous_patient_id,
        patient_code=patient_code,
        quantity=primary_qty,
        pickup_window_mins=payload.pickup_window_mins,
        items_json=items_list,
        status=ReservationStatus.pending.value,
        notes=payload.notes,
    )
    db.add(reservation)
    db.flush()

    record_audit_log(
        db,
        pharmacy_id=payload.pharmacy_id,
        actor_type="PATIENT",
        actor_id=payload.anonymous_patient_id,
        action="reservation.created",
        entity_type="reservation",
        entity_id=reservation.id,
        details={
            "medicine_id": medicine.id,
            "quantity": primary_qty,
            "items_count": len(items_list),
        },
    )
    db.commit()
    db.refresh(reservation)
    return reservation


def list_reservations(
    db: Session,
    *,
    pharmacy_id: Optional[str] = None,
    anonymous_patient_id: Optional[str] = None,
    status_filter: Optional[ReservationStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Reservation], int]:
    if pharmacy_id is None and not anonymous_patient_id:
        raise AppError("Either pharmacy authentication or anonymous_patient_id is required.")

    stmt = select(Reservation)
    count_stmt = select(func.count()).select_from(Reservation)

    if pharmacy_id is not None:
        stmt = stmt.where(Reservation.pharmacy_id == pharmacy_id)
        count_stmt = count_stmt.where(Reservation.pharmacy_id == pharmacy_id)
    if anonymous_patient_id is not None:
        stmt = stmt.where(Reservation.anonymous_patient_id == anonymous_patient_id)
        count_stmt = count_stmt.where(Reservation.anonymous_patient_id == anonymous_patient_id)
    if status_filter is not None:
        stmt = stmt.where(Reservation.status == status_filter.value)
        count_stmt = count_stmt.where(Reservation.status == status_filter.value)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(Reservation.created_at.desc(), Reservation.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total


def get_reservation(
    db: Session,
    *,
    reservation_id: str,
    pharmacy_id: Optional[str] = None,
    anonymous_patient_id: Optional[str] = None,
) -> Reservation:
    if pharmacy_id is None and not anonymous_patient_id:
        raise AppError("Either pharmacy authentication or anonymous_patient_id is required.")

    reservation = db.get(Reservation, reservation_id)
    if reservation is None:
        raise NotFoundError(f"Reservation {reservation_id} not found.")

    if pharmacy_id is not None and reservation.pharmacy_id != pharmacy_id:
        raise NotFoundError(f"Reservation {reservation_id} not found.")
    if (
        pharmacy_id is None
        and anonymous_patient_id is not None
        and reservation.anonymous_patient_id != anonymous_patient_id
    ):
        raise NotFoundError(f"Reservation {reservation_id} not found.")

    return reservation


def confirm_reservation(
    db: Session,
    *,
    pharmacy_id: str,
    reservation_id: str,
    hold_hours: Optional[int] = None,
    notes: Optional[str] = None,
) -> Reservation:
    stmt = select(Reservation).where(
        Reservation.id == reservation_id, Reservation.pharmacy_id == pharmacy_id
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    reservation = db.scalar(stmt)
    if reservation is None:
        raise NotFoundError(f"Reservation {reservation_id} not found.")
    if reservation.status != ReservationStatus.pending.value:
        raise ConflictError(f"Reservation {reservation_id} is already {reservation.status}.")

    items = reservation.items_json or [{"medicine_id": reservation.medicine_id, "qty": reservation.quantity}]
    for entry in items:
        mid = entry["medicine_id"]
        req_qty = max(1, int(entry.get("qty") or reservation.quantity))
        available = get_pharmacy_free_stock(
            db,
            pharmacy_id=pharmacy_id,
            medicine_id=mid,
            lock_batches=True,
        )
        if req_qty > available:
            raise ConflictError(
                f"Insufficient available stock ({available}) to confirm reservation ({req_qty})."
            )

    settings = get_settings()
    hours = hold_hours if hold_hours is not None else settings.default_reservation_hold_hours
    now = utcnow()
    reservation.status = ReservationStatus.confirmed.value
    reservation.confirmed_at = now
    reservation.expires_at = now + timedelta(hours=hours)
    if notes is not None:
        reservation.notes = notes

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action="reservation.confirmed",
        entity_type="reservation",
        entity_id=reservation.id,
        details={
            "medicine_id": reservation.medicine_id,
            "quantity": reservation.quantity,
            "expires_at": reservation.expires_at.isoformat(),
        },
    )
    db.commit()
    db.refresh(reservation)
    return reservation


def mark_reservation_ready(
    db: Session,
    *,
    pharmacy_id: str,
    reservation_id: str,
    notes: Optional[str] = None,
) -> Reservation:
    stmt = select(Reservation).where(
        Reservation.id == reservation_id, Reservation.pharmacy_id == pharmacy_id
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    reservation = db.scalar(stmt)
    if reservation is None:
        raise NotFoundError(f"Reservation {reservation_id} not found.")
    if reservation.status not in (
        ReservationStatus.pending.value,
        ReservationStatus.confirmed.value,
    ):
        raise ConflictError(f"Cannot mark ready in status {reservation.status}.")

    now = utcnow()
    if reservation.expires_at is None:
        settings = get_settings()
        reservation.confirmed_at = reservation.confirmed_at or now
        reservation.expires_at = now + timedelta(hours=settings.default_reservation_hold_hours)

    reservation.status = ReservationStatus.ready.value
    reservation.ready_at = now
    if notes is not None:
        reservation.notes = notes

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action="reservation.ready",
        entity_type="reservation",
        entity_id=reservation.id,
        details={"medicine_id": reservation.medicine_id, "quantity": reservation.quantity},
    )
    db.commit()
    db.refresh(reservation)
    return reservation


def reject_reservation(
    db: Session,
    *,
    pharmacy_id: str,
    reservation_id: str,
    notes: Optional[str] = None,
) -> Reservation:
    reservation = get_reservation(
        db, reservation_id=reservation_id, pharmacy_id=pharmacy_id
    )
    if reservation.status not in (
        ReservationStatus.pending.value,
        ReservationStatus.confirmed.value,
    ):
        raise ConflictError(f"Reservation {reservation_id} is already {reservation.status}.")

    reservation.status = ReservationStatus.rejected.value
    reservation.rejected_at = utcnow()
    if notes is not None:
        reservation.notes = notes

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action="reservation.rejected",
        entity_type="reservation",
        entity_id=reservation.id,
        details={"medicine_id": reservation.medicine_id, "notes": notes},
    )
    db.commit()
    db.refresh(reservation)
    return reservation


def cancel_reservation(
    db: Session,
    *,
    reservation_id: str,
    pharmacy_id: Optional[str] = None,
    anonymous_patient_id: Optional[str] = None,
    notes: Optional[str] = None,
) -> Reservation:
    reservation = get_reservation(
        db,
        reservation_id=reservation_id,
        pharmacy_id=pharmacy_id,
        anonymous_patient_id=anonymous_patient_id,
    )
    if reservation.status not in (
        ReservationStatus.pending.value,
        ReservationStatus.confirmed.value,
        ReservationStatus.ready.value,
    ):
        raise ConflictError(f"Cannot cancel reservation in status {reservation.status}.")

    was_confirmed = reservation.status in (
        ReservationStatus.confirmed.value,
        ReservationStatus.ready.value,
    )
    reservation.status = ReservationStatus.cancelled.value
    reservation.cancelled_at = utcnow()
    if notes is not None:
        reservation.notes = notes

    record_audit_log(
        db,
        pharmacy_id=reservation.pharmacy_id,
        actor_type="PHARMACY" if pharmacy_id is not None else "PATIENT",
        actor_id=pharmacy_id if pharmacy_id is not None else anonymous_patient_id,
        action="reservation.cancelled",
        entity_type="reservation",
        entity_id=reservation.id,
        details={"released_hold": was_confirmed, "quantity": reservation.quantity},
    )
    db.commit()
    db.refresh(reservation)
    return reservation


def expire_stale_reservations(db: Session, *, now: Optional[datetime] = None) -> int:
    """Expire confirmed/ready reservations past expires_at (automatically frees held stock)."""
    current_time = now or utcnow()
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)
    current_naive = current_time.replace(tzinfo=None)

    stale = list(
        db.scalars(
            select(Reservation).where(
                Reservation.status.in_(
                    [ReservationStatus.confirmed.value, ReservationStatus.ready.value]
                ),
                Reservation.expires_at.is_not(None),
                or_(
                    Reservation.expires_at <= current_time,
                    Reservation.expires_at <= current_naive,
                ),
            )
        ).all()
    )

    expired_count = 0
    for res in stale:
        res.status = ReservationStatus.expired.value
        res.expired_at = current_time
        record_audit_log(
            db,
            pharmacy_id=res.pharmacy_id,
            actor_type="SYSTEM",
            actor_id="scheduler",
            action="reservation.expired",
            entity_type="reservation",
            entity_id=res.id,
            details={"medicine_id": res.medicine_id, "quantity": res.quantity},
        )
        expired_count += 1

    if expired_count > 0:
        db.commit()
    return expired_count


def fulfill_reservation(
    db: Session,
    *,
    pharmacy_id: str,
    reservation_id: str,
    notes: Optional[str] = None,
) -> Reservation:
    """Fulfill a confirmed/ready/pending reservation, deducting physical batch stock in FEFO order."""
    stmt = select(Reservation).where(
        Reservation.id == reservation_id, Reservation.pharmacy_id == pharmacy_id
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    reservation = db.scalar(stmt)
    if reservation is None:
        raise NotFoundError(f"Reservation {reservation_id} not found.")
    if reservation.status not in (
        ReservationStatus.confirmed.value,
        ReservationStatus.ready.value,
        ReservationStatus.pending.value,
    ):
        raise ConflictError(f"Cannot fulfill reservation in status {reservation.status}.")

    items = reservation.items_json or [{"medicine_id": reservation.medicine_id, "qty": reservation.quantity}]
    for entry in items:
        mid = entry["medicine_id"]
        req_qty = max(1, int(entry.get("qty") or reservation.quantity))
        batches = get_active_batches(
            db,
            pharmacy_id=pharmacy_id,
            medicine_id=mid,
            lock_rows=True,
        )
        total_physical = sum(max(0, b.quantity) for b in batches)
        if total_physical < req_qty:
            raise ConflictError(
                f"Insufficient physical stock ({total_physical}) to fulfill reservation ({req_qty})."
            )

        remaining = req_qty
        for batch in batches:
            if remaining <= 0:
                break
            if batch.quantity <= 0:
                continue
            take = min(batch.quantity, remaining)
            batch.quantity -= take
            remaining -= take
            record_stock_transaction(
                db,
                pharmacy_id=pharmacy_id,
                medicine_id=mid,
                stock_batch_id=batch.id,
                transaction_type="RESERVATION_FULFILLED",
                quantity_delta=-take,
                balance_after=batch.quantity,
                reference_id=reservation.id,
                notes=notes or "Reservation fulfilled at pharmacy counter",
            )

    now = utcnow()
    reservation.status = ReservationStatus.fulfilled.value
    reservation.fulfilled_at = now
    if notes is not None:
        reservation.notes = notes

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action="reservation.fulfilled",
        entity_type="reservation",
        entity_id=reservation.id,
        details={"medicine_id": reservation.medicine_id, "quantity": reservation.quantity},
    )
    db.commit()
    db.refresh(reservation)
    return reservation
