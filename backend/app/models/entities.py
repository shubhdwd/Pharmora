
from datetime import datetime, date, timezone
import re
from uuid import uuid4
from sqlalchemy import String, DateTime, Date, Boolean, ForeignKey, Integer, Float, Text, UniqueConstraint, Index, func, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.config import settings

# Use generic types for SQLite compatibility in tests; Postgres-specific types are handled in Alembic/migrations.
UUIDType = String(36)
JSONType = JSON

def uuid_str() -> str:
    return str(uuid4())

class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    pharmacy_memberships = relationship("PharmacyUser", back_populates="user")

class Pharmacy(Base):
    __tablename__ = "pharmacies"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    license_no: Mapped[str | None] = mapped_column(String(100), unique=True)
    phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(100), index=True)
    area: Mapped[str | None] = mapped_column(String(120), index=True)
    pincode: Mapped[str | None] = mapped_column(String(20))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    # geom stored as WKT text fallback in SQLite mode; real PostGIS geometry column created in Postgres migration.
    geom_wkt: Mapped[str | None] = mapped_column(String(100), index=True)
    opening_hours: Mapped[dict | None] = mapped_column(JSONType)
    settings_json: Mapped[dict | None] = mapped_column(JSONType)
    billing_software: Mapped[str | None] = mapped_column(String(100))
    sync_mode: Mapped[str] = mapped_column(String(20), default="CONNECTOR", nullable=False)
    consent_given: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    users = relationship("PharmacyUser", back_populates="pharmacy")
    stock_batches = relationship("StockBatch", back_populates="pharmacy")
    api_keys = relationship("PharmacyApiKey", back_populates="pharmacy")

    @property
    def area_cell(self) -> str:
        """Compute coarse area_cell matching search.coarse_area_cell."""
        if self.lat is not None and self.lng is not None:
            return f"{round(self.lat, 2)}:{round(self.lng, 2)}"
        return self.pincode or self.city or "unknown"

class PharmacyUser(Base):
    __tablename__ = "pharmacy_users"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    __table_args__ = (UniqueConstraint("pharmacy_id", "user_id", name="uq_pharmacy_user"),)

    pharmacy = relationship("Pharmacy", back_populates="users")
    user = relationship("User", back_populates="pharmacy_memberships")

class PharmacyApiKey(Base):
    __tablename__ = "pharmacy_api_keys"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    label: Mapped[str | None] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    pharmacy = relationship("Pharmacy", back_populates="api_keys")

class MedicineMaster(Base):
    __tablename__ = "medicine_master"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    brand_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    generic_name: Mapped[str | None] = mapped_column(String(255), index=True)
    salt_composition: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    salt_composition_canonical: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    strength: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    dosage_form: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    pack_size: Mapped[str | None] = mapped_column(String(100))
    category: Mapped[str | None] = mapped_column(String(64), index=True)
    manufacturer: Mapped[str | None] = mapped_column(String(255))
    unit_cost: Mapped[float | None] = mapped_column(Float, default=45.0)
    barcode: Mapped[str | None] = mapped_column(String(64), index=True)
    criticality: Mapped[str] = mapped_column(String(20), default="NORMAL", nullable=False)
    restricted_substitution: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    __table_args__ = (UniqueConstraint("salt_composition_canonical", "strength", "dosage_form", "brand_name", name="uq_medicine_identity"),)

    aliases = relationship("MedicineAlias", back_populates="medicine")

    @property
    def pack_size_int(self) -> int:
        if not self.pack_size:
            return 1
        match = re.search(r"\d+", str(self.pack_size))
        return max(1, int(match.group(0))) if match else 1

class MedicineAlias(Base):
    __tablename__ = "medicine_aliases"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    alias_text: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    alias_normalized: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    medicine_id: Mapped[str] = mapped_column(ForeignKey("medicine_master.id", ondelete="CASCADE"), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(50), default="SEED", nullable=False)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    __table_args__ = (UniqueConstraint("alias_normalized", "medicine_id", name="uq_alias_med"),)

    medicine = relationship("MedicineMaster", back_populates="aliases")

class StockBatch(Base):
    __tablename__ = "stock_batches"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id: Mapped[str] = mapped_column(ForeignKey("medicine_master.id", ondelete="RESTRICT"), nullable=False, index=True)
    batch_no: Mapped[str] = mapped_column(String(100), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    is_quarantined: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    __table_args__ = (UniqueConstraint("pharmacy_id", "medicine_id", "batch_no", name="uq_stock_batch"),)

    pharmacy = relationship("Pharmacy", back_populates="stock_batches")
    medicine = relationship("MedicineMaster")

class SalesDaily(Base):
    __tablename__ = "sales_daily"
    pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), primary_key=True)
    medicine_id: Mapped[str] = mapped_column(ForeignKey("medicine_master.id", ondelete="RESTRICT"), primary_key=True)
    sale_date: Mapped[date] = mapped_column(Date, primary_key=True)
    units_sold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    open_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    stockout_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class SearchEvent(Base):
    __tablename__ = "search_events"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    anon_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    medicine_id: Mapped[str | None] = mapped_column(ForeignKey("medicine_master.id", ondelete="SET NULL"), index=True)
    medicine_query: Mapped[str | None] = mapped_column(String(255))
    area_cell: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    radius_km: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(String(30), default="PATIENT_APP", nullable=False)
    found: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    anon_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id: Mapped[str] = mapped_column(ForeignKey("medicine_master.id", ondelete="CASCADE"), nullable=False, index=True)
    available: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(30), default="PATIENT_APP", nullable=False)

class IngestLog(Base):
    __tablename__ = "ingest_logs"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True)
    file_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    source_file: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    accepted_rows: Mapped[int] = mapped_column(Integer, default=0)
    rejected_rows: Mapped[int] = mapped_column(Integer, default=0)
    unmatched_rows: Mapped[int] = mapped_column(Integer, default=0)
    review_rows: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list | None] = mapped_column(JSONType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    __table_args__ = (UniqueConstraint("pharmacy_id", "file_hash", name="uq_ingest_pharmacy_hash"),)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    pharmacy_id: Mapped[str | None] = mapped_column(ForeignKey("pharmacies.id", ondelete="SET NULL"), index=True)
    actor_type: Mapped[str] = mapped_column(String(30), nullable=False)  # USER/CONNECTOR/SYSTEM/PATIENT
    actor_id: Mapped[str | None] = mapped_column(String(64), index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(255), index=True)
    payload: Mapped[dict | None] = mapped_column(JSONType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

class MedicineMatchReview(Base):
    __tablename__ = "medicine_match_reviews"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True)
    ingest_log_id: Mapped[str | None] = mapped_column(ForeignKey("ingest_logs.id", ondelete="SET NULL"), index=True)
    raw_name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    strength: Mapped[str | None] = mapped_column(String(100))
    dosage_form: Mapped[str | None] = mapped_column(String(100))
    candidates: Mapped[list | None] = mapped_column(JSONType)  # [{medicine_id, score, brand_name, ...}]
    status: Mapped[str] = mapped_column(String(20), default="NEEDS_REVIEW", nullable=False, index=True)
    resolved_medicine_id: Mapped[str | None] = mapped_column(ForeignKey("medicine_master.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MockPrescription(Base):
    __tablename__ = "mock_prescriptions"
    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=uuid_str)
    prescription_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
