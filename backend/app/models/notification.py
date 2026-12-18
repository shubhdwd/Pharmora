from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import MedicineMaster, Pharmacy, new_uuid, utcnow


class NotifySubscription(Base):
    """Anonymous patient subscription for back-in-stock medicine alerts in an area."""

    __tablename__ = "notify_subscriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    anonymous_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    medicine_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("medicine_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    area_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    last_notified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    medicine: Mapped["MedicineMaster"] = relationship("MedicineMaster")


class Notification(Base):
    """In-app notification delivered when a subscribed medicine becomes available."""

    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    subscription_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("notify_subscriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    anonymous_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    medicine_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("medicine_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pharmacy_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="in_app")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="unread", index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    subscription: Mapped["NotifySubscription"] = relationship("NotifySubscription")
    medicine: Mapped["MedicineMaster"] = relationship("MedicineMaster")
    pharmacy: Mapped["Pharmacy"] = relationship("Pharmacy")
