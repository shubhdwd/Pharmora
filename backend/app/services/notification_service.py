from datetime import date
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.base import MedicineMaster, Pharmacy, StockBatch, utcnow
from app.models.notification import Notification, NotifySubscription
from app.schemas.notification import NotificationStatus, NotifySubscriptionCreate
from app.services.inventory_service import get_pharmacy_free_stock
from app.services.notification_provider import (
    InAppNotificationProvider,
    NotificationDeliveryProvider,
)


def _pharmacy_area_keys(pharmacy: Pharmacy) -> list[str]:
    keys = [pharmacy.area_cell]
    if pharmacy.pincode:
        keys.append(pharmacy.pincode)
    if pharmacy.city:
        keys.append(pharmacy.city)
    return [k for k in dict.fromkeys(keys) if k]


def subscribe_back_in_stock(
    db: Session, *, payload: NotifySubscriptionCreate
) -> NotifySubscription:
    """Subscribe an anonymous user to back-in-stock notifications for a medicine in an area."""
    medicine = db.get(MedicineMaster, payload.medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine {payload.medicine_id} not found.")

    existing = db.scalar(
        select(NotifySubscription).where(
            NotifySubscription.anonymous_user_id == payload.anonymous_user_id,
            NotifySubscription.medicine_id == payload.medicine_id,
            NotifySubscription.area_code == payload.area_code,
            NotifySubscription.is_active.is_(True),
        )
    )
    if existing is not None:
        raise ConflictError(
            "An active back-in-stock subscription already exists for this medicine and area."
        )

    sub = NotifySubscription(
        anonymous_user_id=payload.anonymous_user_id,
        medicine_id=payload.medicine_id,
        area_code=payload.area_code,
        is_active=True,
    )
    db.add(sub)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "An active back-in-stock subscription already exists for this medicine and area."
        ) from exc
    db.refresh(sub)
    return sub


def unsubscribe_back_in_stock(
    db: Session, *, subscription_id: str, anonymous_user_id: str
) -> None:
    """Deactivate a subscription owned by the anonymous user."""
    sub = db.scalar(
        select(NotifySubscription).where(
            NotifySubscription.id == subscription_id,
            NotifySubscription.anonymous_user_id == anonymous_user_id,
            NotifySubscription.is_active.is_(True),
        )
    )
    if sub is None:
        raise NotFoundError(f"Subscription {subscription_id} not found.")

    sub.is_active = False
    db.commit()


def list_notifications(
    db: Session,
    *,
    anonymous_user_id: str,
    status_filter: Optional[NotificationStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Notification], int]:
    stmt = select(Notification).where(Notification.anonymous_user_id == anonymous_user_id)
    count_stmt = (
        select(func.count())
        .select_from(Notification)
        .where(Notification.anonymous_user_id == anonymous_user_id)
    )
    if status_filter is not None:
        stmt = stmt.where(Notification.status == status_filter.value)
        count_stmt = count_stmt.where(Notification.status == status_filter.value)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total


def mark_notification_read(
    db: Session, *, notification_id: str, anonymous_user_id: str
) -> Notification:
    notification = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.anonymous_user_id == anonymous_user_id,
        )
    )
    if notification is None:
        raise NotFoundError(f"Notification {notification_id} not found.")

    if notification.status != NotificationStatus.read.value:
        notification.status = NotificationStatus.read.value
        notification.read_at = utcnow()
        db.commit()
        db.refresh(notification)
    return notification


def trigger_notifications_for_medicine(
    db: Session,
    *,
    pharmacy_id: str,
    medicine_id: str,
    provider: Optional[NotificationDeliveryProvider] = None,
) -> int:
    """Trigger notifications for active subscriptions in the pharmacy's area, avoiding duplicates."""
    pharmacy = db.get(Pharmacy, pharmacy_id)
    medicine = db.get(MedicineMaster, medicine_id)
    if pharmacy is None or medicine is None:
        return 0

    area_keys = _pharmacy_area_keys(pharmacy)
    if not area_keys:
        return 0

    delivery = provider or InAppNotificationProvider()
    subs = list(
        db.scalars(
            select(NotifySubscription).where(
                NotifySubscription.medicine_id == medicine_id,
                NotifySubscription.area_code.in_(area_keys),
                NotifySubscription.is_active.is_(True),
            )
        ).all()
    )

    created_count = 0
    now = utcnow()
    for sub in subs:
        already_sent = db.scalar(
            select(Notification.id).where(
                Notification.subscription_id == sub.id,
                Notification.pharmacy_id == pharmacy_id,
            )
        )
        if already_sent is not None:
            continue

        msg = f"{medicine.brand_name} is back in stock at {pharmacy.name} ({pharmacy.area_cell})."
        delivery.deliver(db, subscription=sub, pharmacy_id=pharmacy_id, message=msg)
        sub.last_notified_at = now
        created_count += 1

    if created_count > 0:
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return 0
    return created_count


def process_pending_notification_triggers(
    db: Session,
    *,
    provider: Optional[NotificationDeliveryProvider] = None,
) -> int:
    """Scan active subscriptions and trigger notifications where unreserved stock is available."""
    today = date.today()
    active_subs = list(
        db.scalars(
            select(NotifySubscription).where(NotifySubscription.is_active.is_(True))
        ).all()
    )
    if not active_subs:
        return 0

    total_triggered = 0
    checked_pairs: set[tuple[str, str]] = set()
    for sub in active_subs:
        key = (sub.medicine_id, sub.area_code)
        if key in checked_pairs:
            continue
        checked_pairs.add(key)

        candidate_pharmacies = list(
            db.scalars(
                select(Pharmacy)
                .join(StockBatch, StockBatch.pharmacy_id == Pharmacy.id)
                .where(
                    StockBatch.medicine_id == sub.medicine_id,
                    Pharmacy.is_active.is_(True),
                    StockBatch.is_quarantined.is_(False),
                    or_(StockBatch.expiry_date.is_(None), StockBatch.expiry_date >= today),
                    StockBatch.quantity > 0,
                )
                .distinct()
            ).all()
        )
        for ph in candidate_pharmacies:
            if sub.area_code not in _pharmacy_area_keys(ph):
                continue
            if get_pharmacy_free_stock(db, pharmacy_id=ph.id, medicine_id=sub.medicine_id) > 0:
                total_triggered += trigger_notifications_for_medicine(
                    db, pharmacy_id=ph.id, medicine_id=sub.medicine_id, provider=provider
                )

    return total_triggered
