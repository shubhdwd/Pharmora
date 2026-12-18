from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ReorderStatus(str, Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"


class ReorderGenerateRequest(BaseModel):
    medicine_id: str = Field(..., min_length=1, max_length=36)
    supplier_id: Optional[str] = Field(default=None, min_length=1, max_length=36)
    review_period_days: int = Field(default=7, ge=0, le=90)
    lead_time_days: Optional[int] = Field(default=None, ge=0, le=90)
    safety_stock: Optional[int] = Field(default=None, ge=0)
    moq: Optional[int] = Field(default=None, ge=1)
    daily_demand_estimate: Optional[float] = Field(default=None, ge=0.0)


class ReorderDecisionRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=1000)


class ReorderSuggestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    pharmacy_id: str
    medicine_id: str
    supplier_id: Optional[str]
    available_stock: int
    pending_orders: int
    daily_demand_estimate: float
    lead_time_days: int
    review_period_days: int
    safety_stock: int
    reorder_point: int
    order_up_to_level: int
    moq: int
    pack_size: int
    suggested_quantity: int
    status: str
    explanation: str
    decision_note: Optional[str]
    decided_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
