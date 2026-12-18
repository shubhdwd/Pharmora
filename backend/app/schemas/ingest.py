
from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Any

class DailySaleIn(BaseModel):
    date: date
    units_sold: int = Field(ge=0)
    pharmacy_open: bool = True
    stockout: bool = False

class IngestRow(BaseModel):
    row_id: str | None = None
    medicine_name: str
    salt: str | None = None
    strength: str | None = None
    form: str | None = None
    batch_no: str
    expiry_date: date | None = None
    quantity: int = Field(ge=0)
    mrp: float | None = None
    recorded_at: datetime
    daily_sales: list[DailySaleIn] = []

class IngestBatchRequest(BaseModel):
    file_hash: str = Field(min_length=8)
    source_file: str | None = None
    exported_at: datetime | None = None
    rows: list[IngestRow]

class IngestRowError(BaseModel):
    row_id: str | None = None
    code: str
    message: str

class IngestBatchResponse(BaseModel):
    ingest_id: str | None = None
    status: str
    total_rows: int
    accepted_rows: int
    rejected_rows: int
    unmatched_rows: int
    review_rows: int
    duplicate: bool = False
    existing_ingest_id: str | None = None
    errors: list[IngestRowError] = []
