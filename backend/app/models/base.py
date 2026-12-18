from datetime import datetime, timezone
import re
from typing import Optional
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.entities import (
    AuditLog,
    Feedback,
    IngestLog,
    MedicineAlias,
    MedicineMaster,
    MedicineMatchReview,
    MockPrescription,
    Pharmacy,
    PharmacyApiKey,
    PharmacyUser,
    SalesDaily,
    SearchEvent,
    StockBatch,
    User,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


def parse_pack_size(raw: Optional[str]) -> int:
    """Parse pack_size string (e.g. '15 tablets' or '10') into a positive integer."""
    if not raw:
        return 1
    match = re.search(r"\d+", str(raw))
    if match:
        val = int(match.group(0))
        return max(1, val)
    return 1


class Supplier(Base):
    """Supplier configuration per pharmacy (or global default when pharmacy_id is NULL)."""

    __tablename__ = "suppliers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    pharmacy_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    min_order_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class StockTransaction(Base):
    """Immutable ledger of inventory movements for reconciliation and auditability."""

    __tablename__ = "stock_transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    pharmacy_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medicine_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("medicine_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stock_batch_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("stock_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )


__all__ = [
    "AuditLog",
    "Feedback",
    "IngestLog",
    "MedicineAlias",
    "MedicineMaster",
    "MedicineMatchReview",
    "MockPrescription",
    "Pharmacy",
    "PharmacyApiKey",
    "PharmacyUser",
    "SalesDaily",
    "SearchEvent",
    "StockBatch",
    "StockTransaction",
    "Supplier",
    "User",
    "new_uuid",
    "parse_pack_size",
    "utcnow",
]
