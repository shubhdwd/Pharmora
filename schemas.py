"""Pydantic schemas mirroring PostgreSQL tables and teammate handoff JSON contracts.

Includes the 5 required schema gap fixes:
1. forecast_error table
2. pending_orders table
3. review_queue table
4. nullable batch_no on alert for M3 batch-level expiry tracking
5. nullable medicine_id override on supplier
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class MasterDrug(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    brand_name: str
    salt_set: str  # canonical sorted salt names joined by "+"
    strength: str
    form: str
    pack_size: int = Field(ge=1)
    category: str
    seasonality_type: Literal["monsoon_peak", "winter_peak", "chronic_flat", "intermittent"]
    criticality: bool = False
    restricted_substitution: bool = False
    unit_cost_inr: float = Field(gt=0)
    default_shelf_life_days: int = Field(ge=30)


class Pharmacy(BaseModel):
    id: str
    name: str
    area_cell: str
    lat: float
    lng: float
    store_size: Literal["small", "medium", "large"]
    sync_mode: Literal["connector", "manual"]
    billing_software: Literal["BillingA", "BillingB"]
    open_time: str
    close_time: str
    consent: bool = True
    last_sync_at: datetime


class Supplier(BaseModel):
    """Supplier lead-time config with nullable medicine_id override (Gap Fix #5)."""

    id: str
    pharmacy_id: str
    medicine_id: Optional[str] = None  # NULL = default for pharmacy
    supplier_name: str
    lead_time_days: int = Field(ge=1)
    moq: int = Field(ge=1)
    review_period_days: int = Field(ge=1)


class PendingOrder(BaseModel):
    """In-transit purchase orders table (Gap Fix #2)."""

    id: str
    pharmacy_id: str
    medicine_id: str
    qty: int = Field(ge=0)
    expected_date: date
    status: Literal["in_transit", "delayed", "received", "cancelled"] = "in_transit"


class StockBatch(BaseModel):
    pharmacy_id: str
    medicine_id: str
    batch_no: str
    qty: int = Field(ge=0)
    expiry_date: date
    as_of: date


class ReviewQueueItem(BaseModel):
    """Medicine name matching review queue table (Gap Fix #3)."""

    id: str
    raw_name: str
    extracted_strength: Optional[str] = None
    extracted_form: Optional[str] = None
    candidate_medicine_id: Optional[str] = None
    score: float = Field(ge=0.0, le=100.0)
    status: Literal["accept", "review", "reject", "confirmed"] = "review"
    source_file: str


class ForecastRecord(BaseModel):
    pharmacy_id: str
    medicine_id: str
    as_of_date: date
    horizon_days: int
    p10: float = Field(ge=0.0)
    p50: float = Field(ge=0.0)
    p90: float = Field(ge=0.0)
    tier: Literal["cold_start", "mid_history", "intermittent", "xgb_global"]
    model_version: str
    fallback_used: bool = False
    fallback_reason: Optional[str] = None


class ForecastErrorRecord(BaseModel):
    """Forecast error tracking table (Gap Fix #1)."""

    pharmacy_id: str
    medicine_id: str
    date: date
    horizon_days: int
    predicted_p50: float = Field(ge=0.0)
    actual: float = Field(ge=0.0)
    abs_error: float = Field(ge=0.0)
    wape_4w: Optional[float] = Field(default=None, ge=0.0)
    used_fallback: bool = False
    model_version: str


class AlertRecord(BaseModel):
    """Shortage (M2) and Expiry (M3) alerts with nullable batch_no (Gap Fix #4).

    Uniqueness key: (pharmacy_id, medicine_id, type, batch_no)
    """

    id: str
    pharmacy_id: str
    medicine_id: str
    type: Literal["shortage", "expiry"]
    batch_no: Optional[str] = None  # NULL for shortage; populated for expiry
    severity: Literal["High", "Medium", "Low"]
    status: Literal["open", "resolved"] = "open"
    as_of_date: date
    days_to_stockout: Optional[float] = None
    risk_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    days_to_expiry: Optional[int] = None
    at_risk_units_p10: Optional[float] = None
    at_risk_units_p50: Optional[float] = None
    at_risk_units_p90: Optional[float] = None
    suggested_action: Optional[str] = None
    reason_text: str


class ReorderSuggestion(BaseModel):
    pharmacy_id: str
    medicine_id: str
    as_of_date: date
    current_stock: float
    pending_qty: int
    lead_time_days: int
    review_period_days: int
    pack_size: int
    moq: int
    mu_l: float
    sigma_l: float
    safety_stock: float
    reorder_point: float
    order_up_to: float
    recommended_qty: int = Field(ge=0)
    order_by_date: Optional[date] = None
    shelf_life_capped: bool = False
    accepted: bool = False  # audit trail flag for pharmacist acceptance
    reason_text: str


class SubstituteCandidate(BaseModel):
    medicine_id: str
    brand_name: str
    salt_set: str
    strength: str
    form: str
    pharmacy_id: str
    pharmacy_name: str
    distance_km: float
    stock_status: Literal["In stock", "Low", "Out"]
    confidence: float = Field(ge=0.0, le=1.0)


class SubstituteAuditPayload(BaseModel):
    source_medicine_id: str
    source_brand_name: str
    restricted_blocked: bool
    block_reason: Optional[str] = None
    suggested_ids: list[str]
    candidates: list[SubstituteCandidate]
    label: str = "confirm with pharmacist"


class SurplusMatchResult(BaseModel):
    listing_pharmacy_id: str
    target_pharmacy_id: str
    medicine_id: str
    batch_no: Optional[str] = None
    listed_qty: int
    needed_qty: float
    shortage_severity: Literal["High", "Medium"]
    distance_km: float
    match_score: float
