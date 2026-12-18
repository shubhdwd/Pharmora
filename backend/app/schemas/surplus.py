from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class SurplusListingStatus(str, Enum):
    available = "available"
    partially_claimed = "partially_claimed"
    claimed = "claimed"
    cancelled = "cancelled"
    expired = "expired"


class SurplusRequestStatus(str, Enum):
    requested = "requested"
    accepted = "accepted"
    declined = "declined"
    completed = "completed"
    cancelled = "cancelled"


class SurplusListingCreate(BaseModel):
    medicine_id: str = Field(..., min_length=1, max_length=36)
    batch_id: str = Field(..., min_length=1, max_length=36)
    available_quantity: int = Field(..., gt=0)
    expiry_date: Optional[date] = None
    price_mode: str = Field(default="at_cost", max_length=32)
    notes: Optional[str] = Field(default=None, max_length=1000)


class SurplusListingUpdate(BaseModel):
    available_quantity: Optional[int] = Field(default=None, ge=0)
    status: Optional[SurplusListingStatus] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class SurplusListingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    pharmacy_id: str
    medicine_id: str
    batch_id: str
    batch_no: Optional[str] = None
    available_quantity: int
    expiry_date: date
    status: str
    price_mode: str = "at_cost"
    notes: Optional[str]
    distance_km: Optional[float] = None
    match_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime


class SurplusShortageMatch(BaseModel):
    pharmacy_id: str
    pharmacy_name: str
    distance_km: Optional[float] = None
    shortage_risk: str
    match_score: float
    reason: str


class SurplusRequestCreate(BaseModel):
    requested_quantity: int = Field(..., gt=0)
    note: Optional[str] = Field(default=None, max_length=1000)


class SurplusRequestUpdate(BaseModel):
    status: SurplusRequestStatus
    note: Optional[str] = Field(default=None, max_length=1000)


class SurplusRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    listing_id: str
    medicine_id: Optional[str] = None
    owner_pharmacy_id: Optional[str] = None
    requesting_pharmacy_id: str
    requested_quantity: int
    status: str
    note: Optional[str]
    responded_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
