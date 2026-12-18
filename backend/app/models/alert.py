from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import MedicineMaster, Pharmacy, StockBatch, new_uuid, utcnow


class Alert(Base):
    """Shortage and expiry alerts owned by a pharmacy."""

    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    pharmacy_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medicine_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("medicine_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stock_batch_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("stock_batches.id", ondelete="SET NULL"), nullable=True
    )
    alert_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False, default="medium", index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open", index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    dismissed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    pharmacy: Mapped["Pharmacy"] = relationship("Pharmacy")
    medicine: Mapped["MedicineMaster"] = relationship("MedicineMaster")
    stock_batch: Mapped[Optional["StockBatch"]] = relationship("StockBatch")
