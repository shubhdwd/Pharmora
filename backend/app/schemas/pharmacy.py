
from pydantic import BaseModel, Field
from typing import Any

class PharmacyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    license_no: str | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    area: str | None = None
    pincode: str | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    opening_hours: dict[str, Any] | None = None
    billing_software: str | None = None
    sync_mode: str = "CONNECTOR"
    consent_given: bool = True

class PharmacyUpdate(BaseModel):
    name: str | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    area: str | None = None
    pincode: str | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    opening_hours: dict[str, Any] | None = None
    billing_software: str | None = None
    sync_mode: str | None = None
    consent_given: bool | None = None
    is_active: bool | None = None

class PharmacyOut(BaseModel):
    id: str
    name: str
    license_no: str | None
    phone: str | None
    address: str | None
    city: str | None
    area: str | None = None
    pincode: str | None
    lat: float | None
    lng: float | None
    opening_hours: dict[str, Any] | None
    settings_json: dict[str, Any] | None = None
    billing_software: str | None
    sync_mode: str
    consent_given: bool
    last_sync_at: str | None
    is_active: bool
    model_config = {"from_attributes": True}

class PharmacyUserCreate(BaseModel):
    user_id: str
    role: str = "PHARMACY_STAFF"

class ConnectorKeyOut(BaseModel):
    api_key: str
    key_id: str
    created_at: str
