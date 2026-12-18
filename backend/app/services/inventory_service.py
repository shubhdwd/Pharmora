from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.base import StockBatch, utcnow
from app.models.reservation import Reservation


def get_active_batches(
    db: Session,
    *,
    pharmacy_id: str,
    medicine_id: str,
    lock_rows: bool = False,
) -> list[StockBatch]:
    """Return non-quarantined, non-expired stock batches in FEFO order."""
    today = date.today()
    stmt = (
        select(StockBatch)
        .where(
            StockBatch.pharmacy_id == pharmacy_id,
            StockBatch.medicine_id == medicine_id,
            StockBatch.is_quarantined.is_(False),
            or_(StockBatch.expiry_date.is_(None), StockBatch.expiry_date >= today),
        )
        .order_by(StockBatch.expiry_date.asc(), StockBatch.id.asc())
    )
    if lock_rows and db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return list(db.scalars(stmt).all())


def get_active_reserved_quantity(
    db: Session,
    *,
    pharmacy_id: str,
    medicine_id: str,
    now: Optional[datetime] = None,
) -> int:
    """Sum quantities of non-expired confirmed reservations for a pharmacy + medicine."""
    ref_now = now or utcnow()
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)
    ref_naive = ref_now.replace(tzinfo=None)

    reserved = db.scalar(
        select(func.coalesce(func.sum(Reservation.quantity), 0)).where(
            Reservation.pharmacy_id == pharmacy_id,
            Reservation.medicine_id == medicine_id,
            Reservation.status.in_(["confirmed", "ready"]),
            or_(
                Reservation.expires_at.is_(None),
                Reservation.expires_at > ref_now,
                Reservation.expires_at > ref_naive,
            ),
        )
    )
    return int(reserved or 0)


def get_pharmacy_free_stock(
    db: Session,
    *,
    pharmacy_id: str,
    medicine_id: str,
    lock_batches: bool = False,
) -> int:
    """Compute unreserved available stock without mutating Dev 1 stock_batches."""
    batches = get_active_batches(
        db,
        pharmacy_id=pharmacy_id,
        medicine_id=medicine_id,
        lock_rows=lock_batches,
    )
    total_qty = sum(max(0, b.quantity) for b in batches)
    reserved_qty = get_active_reserved_quantity(
        db, pharmacy_id=pharmacy_id, medicine_id=medicine_id
    )
    return max(0, total_qty - reserved_qty)
