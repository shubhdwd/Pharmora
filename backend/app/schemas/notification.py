from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class NotificationStatus(str, Enum):
    unread = "unread"
    read = "read"


class NotifySubscriptionCreate(BaseModel):
    anonymous_user_id: str = Field(..., min_length=3, max_length=128)
    medicine_id: str = Field(..., min_length=1, max_length=36)
    area_code: str = Field(..., min_length=2, max_length=64)


class NotifySubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    anonymous_user_id: str
    medicine_id: str
    area_code: str
    is_active: bool
    last_notified_at: Optional[datetime]
    created_at: datetime


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    subscription_id: str
    anonymous_user_id: str
    medicine_id: str
    pharmacy_id: str
    channel: str
    status: str
    message: str
    read_at: Optional[datetime]
    created_at: datetime
