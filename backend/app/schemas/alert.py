from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class AlertType(str, Enum):
    shortage = "shortage"
    expiry = "expiry"


class AlertRiskLevel(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class AlertStatus(str, Enum):
    open = "open"
    acknowledged = "acknowledged"
    dismissed = "dismissed"
    resolved = "resolved"


class AlertCreate(BaseModel):
    medicine_id: str = Field(..., min_length=1, max_length=36)
    stock_batch_id: Optional[str] = Field(default=None, min_length=1, max_length=36)
    alert_type: AlertType
    risk_level: AlertRiskLevel = AlertRiskLevel.medium
    reason: str = Field(..., min_length=3, max_length=1000)


class AlertTransitionNote(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=1000)


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    pharmacy_id: str
    medicine_id: str
    stock_batch_id: Optional[str]
    alert_type: str
    risk_level: str
    status: str
    reason: str
    created_at: datetime
    updated_at: datetime
    acknowledged_at: Optional[datetime]
    dismissed_at: Optional[datetime]
    resolved_at: Optional[datetime]
