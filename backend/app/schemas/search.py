from pydantic import BaseModel, Field
from datetime import datetime
from typing import Any


class PrescriptionItemIn(BaseModel):
    name: str
    strength: str | None = None
    form: str | None = None
    qty: int = 1


class PrescriptionParseRequest(BaseModel):
    input_type: str = "STRUCTURED_JSON"  # STRUCTURED_JSON | QR_PAYLOAD | MOCK_ID | RAW_TEXT
    prescription_id: str | None = None
    anon_id: str | None = None
    payload: str | None = None
    items: list[PrescriptionItemIn] = []


class ParsedItem(BaseModel):
    input_name: str
    medicine_id: str | None = None
    matched_brand_name: str | None = None
    match_confidence: float = 0.0
    needs_confirmation: bool = False
    extracted_strength: str | None = None
    extracted_form: str | None = None
    extracted_frequency: str | None = None
    duration_days: int | None = None
    requested_qty: int = 1
    candidates: list[dict[str, Any]] = []


class PrescriptionParseResponse(BaseModel):
    prescription_id: str | None = None
    issued_by: str | None = None
    clinic: str | None = None
    issued_on: str | None = None
    parsed_items: list[ParsedItem]
    unmatched_items: list[str] = []


class SearchItemIn(BaseModel):
    medicine_id: str
    requested_qty: int = 1


class SearchRequest(BaseModel):
    anon_id: str = Field(min_length=4)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_km: float = Field(default=5.0, gt=0, le=50)
    items: list[SearchItemIn]


class SubstituteOut(BaseModel):
    medicine_id: str
    brand_name: str
    salt_composition: str
    strength: str
    dosage_form: str
    confidence: float
    distance_km: float | None = None
    confirm_with_pharmacist: bool = True
    reason: str


class SearchMedicineStatus(BaseModel):
    medicine_id: str
    status: str
    confidence: float
    confidence_label: str
    est_quantity: float
    last_sync_at: datetime | None = None
    explanation: str
    substitutes: list[SubstituteOut] = []


class PharmacySearchResult(BaseModel):
    pharmacy_id: str
    name: str
    address: str | None = None
    area: str | None = None
    city: str | None = None
    pincode: str | None = None
    lat: float | None = None
    lng: float | None = None
    phone: str | None = None
    opening_hours: dict[str, Any] | None = None
    distance_km: float
    last_sync_at: datetime | None = None
    coverage: float
    mean_confidence: float
    rank_score: float
    items: list[SearchMedicineStatus]


class SearchResponse(BaseModel):
    best_single_pharmacy: PharmacySearchResult | None = None
    results: list[PharmacySearchResult]


class DigitalPrescriptionUploadResponse(BaseModel):
    filename: str
    detected_format: str
    prescription_id: str | None = None
    issued_by: str | None = None
    clinic: str | None = None
    issued_on: str | None = None
    parsed_items: list[ParsedItem]
    unmatched_items: list[str] = []
    warnings: list[str] = []
    availability: SearchResponse | None = None


class SubstituteAnalyticsRequest(BaseModel):
    medicine_id: str
    action: str = "shown"
    anon_id: str = "anon"


class FeedbackRequest(BaseModel):
    anon_id: str = Field(min_length=4)
    pharmacy_id: str
    medicine_id: str
    available: bool
    reported_at: datetime | None = None
    source: str = "PATIENT_APP"


class FeedbackResponse(BaseModel):
    id: str
    accepted: bool = True
