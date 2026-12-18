from typing import Protocol

from sqlalchemy.orm import Session

from app.models.notification import Notification, NotifySubscription


class NotificationDeliveryProvider(Protocol):
    """Abstraction for notification delivery channels (in-app, SMS, WhatsApp, push)."""

    channel_name: str

    def deliver(
        self,
        db: Session,
        *,
        subscription: NotifySubscription,
        pharmacy_id: str,
        message: str,
    ) -> Notification:
        """Persist or dispatch a notification for a subscription."""


class InAppNotificationProvider:
    """Default in-app notification delivery provider (no external paid APIs)."""

    channel_name = "in_app"

    def deliver(
        self,
        db: Session,
        *,
        subscription: NotifySubscription,
        pharmacy_id: str,
        message: str,
    ) -> Notification:
        notification = Notification(
            subscription_id=subscription.id,
            anonymous_user_id=subscription.anonymous_user_id,
            medicine_id=subscription.medicine_id,
            pharmacy_id=pharmacy_id,
            channel=self.channel_name,
            status="unread",
            message=message,
        )
        db.add(notification)
        return notification
