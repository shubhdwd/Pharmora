from typing import Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.notification import NotifySubscription
from app.schemas.common import PaginatedResponse
from app.schemas.notification import (
    NotificationResponse,
    NotificationStatus,
    NotifySubscriptionCreate,
    NotifySubscriptionResponse,
)
from app.services import notification_service

router = APIRouter(tags=["Back-in-Stock Notifications"])


@router.get("/notify", response_model=list[NotifySubscriptionResponse])
def list_subscriptions_endpoint(
    anonymous_user_id: str = Query(..., min_length=3, max_length=128),
    db: Session = Depends(get_db),
) -> list[NotifySubscriptionResponse]:
    subs = (
        db.query(NotifySubscription)
        .filter(
            NotifySubscription.anonymous_user_id == anonymous_user_id,
            NotifySubscription.is_active.is_(True),
        )
        .order_by(NotifySubscription.created_at.desc())
        .all()
    )
    return [NotifySubscriptionResponse.model_validate(s) for s in subs]


@router.post(
    "/notify",
    response_model=NotifySubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
def subscribe_notify_endpoint(
    payload: NotifySubscriptionCreate,
    db: Session = Depends(get_db),
) -> NotifySubscriptionResponse:
    sub = notification_service.subscribe_back_in_stock(db, payload=payload)
    return NotifySubscriptionResponse.model_validate(sub)


@router.delete("/notify/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe_notify_endpoint(
    subscription_id: str,
    anonymous_user_id: str = Query(..., min_length=3, max_length=128),
    db: Session = Depends(get_db),
) -> Response:
    notification_service.unsubscribe_back_in_stock(
        db, subscription_id=subscription_id, anonymous_user_id=anonymous_user_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/notifications", response_model=PaginatedResponse[NotificationResponse])
def list_notifications_endpoint(
    anonymous_user_id: str = Query(..., min_length=3, max_length=128),
    status_filter: Optional[NotificationStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedResponse[NotificationResponse]:
    items, total = notification_service.list_notifications(
        db,
        anonymous_user_id=anonymous_user_id,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[NotificationResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch("/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read_endpoint(
    notification_id: str,
    anonymous_user_id: str = Query(..., min_length=3, max_length=128),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    notification = notification_service.mark_notification_read(
        db, notification_id=notification_id, anonymous_user_id=anonymous_user_id
    )
    return NotificationResponse.model_validate(notification)
