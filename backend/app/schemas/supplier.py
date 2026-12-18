from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class SupplierCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    contact_email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=50)
    lead_time_days: int = Field(default=3, ge=1, le=90)
    min_order_quantity: int = Field(default=1, ge=1, le=100000)


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    pharmacy_id: Optional[str]
    name: str
    contact_email: Optional[str]
    phone: Optional[str]
    lead_time_days: int
    min_order_quantity: int
    is_active: bool
    created_at: datetime
