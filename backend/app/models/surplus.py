from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import MedicineMaster, Pharmacy, StockBatch, new_uuid, utcnow


class SurplusListing(Base):
    """Pharmacy-to-pharmacy surplus medicine listing."""

    __tablename__ = "surplus_listings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    pharmacy_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medicine_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("medicine_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("stock_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    available_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="available", index=True)
    price_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="at_cost")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    pharmacy: Mapped["Pharmacy"] = relationship("Pharmacy")
    medicine: Mapped["MedicineMaster"] = relationship("MedicineMaster")
    batch: Mapped["StockBatch"] = relationship("StockBatch")

    @property
    def batch_no(self) -> Optional[str]:
        return self.batch.batch_no if self.batch else None


class SurplusRequest(Base):
    """Request from another pharmacy to claim a surplus listing."""

    __tablename__ = "surplus_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    listing_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("surplus_listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requesting_pharmacy_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requested_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="requested", index=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    listing: Mapped["SurplusListing"] = relationship("SurplusListing")
    requesting_pharmacy: Mapped["Pharmacy"] = relationship("Pharmacy")

    @property
    def medicine_id(self) -> Optional[str]:
        return self.listing.medicine_id if self.listing else None

    @property
    def owner_pharmacy_id(self) -> Optional[str]:
        return self.listing.pharmacy_id if self.listing else None
