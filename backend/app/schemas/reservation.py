from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ReservationStatus(str, Enum):
    pending = "pending"
    confirmed = "confirmed"
    ready = "ready"
    rejected = "rejected"
    expired = "expired"
    cancelled = "cancelled"
    fulfilled = "fulfilled"


class ReservationItemSchema(BaseModel):
    medicine_id: str = Field(..., min_length=1, max_length=36)
    name: Optional[str] = None
    qty: int = Field(default=1, ge=1)


class ReservationCreate(BaseModel):
    pharmacy_id: str = Field(..., min_length=1, max_length=36)
    medicine_id: Optional[str] = Field(default=None, max_length=36)
    anonymous_patient_id: str = Field(..., min_length=3, max_length=128)
    patient_code: Optional[str] = Field(default=None, max_length=64)
    quantity: int = Field(default=1, gt=0)
    pickup_window_mins: int = Field(default=60, ge=15, le=480)
    items: Optional[list[ReservationItemSchema]] = None
    notes: Optional[str] = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _ensure_medicine_or_items(self):
        if not self.medicine_id and (not self.items or len(self.items) == 0):
            raise ValueError("Either medicine_id or items is required.")
        if not self.medicine_id and self.items:
            self.medicine_id = self.items[0].medicine_id
            if self.quantity == 1 and self.items[0].qty > 1:
                self.quantity = self.items[0].qty
        return self


class ReservationConfirmRequest(BaseModel):
    hold_hours: Optional[int] = Field(default=None, ge=1, le=168)
    notes: Optional[str] = Field(default=None, max_length=1000)


class ReservationActionNote(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=1000)


class ReservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    pharmacy_id: str
    medicine_id: str
    anonymous_patient_id: str
    patient_code: Optional[str] = None
    quantity: int
    pickup_window_mins: int = 60
    items_json: Optional[list] = None
    status: str
    notes: Optional[str]
    expires_at: Optional[datetime]
    confirmed_at: Optional[datetime]
    ready_at: Optional[datetime] = None
    rejected_at: Optional[datetime]
    cancelled_at: Optional[datetime]
    expired_at: Optional[datetime]
    fulfilled_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
