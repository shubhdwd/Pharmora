from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import MedicineMaster, Pharmacy, Supplier, new_uuid, utcnow


class ReorderSuggestion(Base):
    """Rule-based (later ML-compatible) reorder suggestion for a pharmacy."""

    __tablename__ = "reorder_suggestions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    pharmacy_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medicine_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("medicine_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    available_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    pending_orders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    daily_demand_estimate: Mapped[float] = mapped_column(Float, nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    review_period_days: Mapped[int] = mapped_column(Integer, nullable=False)
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    reorder_point: Mapped[int] = mapped_column(Integer, nullable=False)
    order_up_to_level: Mapped[int] = mapped_column(Integer, nullable=False)
    moq: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    pack_size: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    suggested_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    decision_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    pharmacy: Mapped["Pharmacy"] = relationship("Pharmacy")
    medicine: Mapped["MedicineMaster"] = relationship("MedicineMaster")
    supplier: Mapped[Optional["Supplier"]] = relationship("Supplier")
