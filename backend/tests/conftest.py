from collections.abc import Generator
from datetime import date, timedelta
import os

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-minimum-32-bytes-long-key")
os.environ.setdefault("SCHEDULER_ENABLED", "false")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.auth import create_access_token
from app.database import Base, get_db
from app.main import app
from app.models.base import MedicineMaster, Pharmacy, StockBatch, Supplier


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create an isolated in-memory SQLite database per test."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated test DB session."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def seed_data(db_session: Session) -> dict:
    """Seed pharmacies, medicines, supplier, and initial stock batches using Dev 1 schema."""
    pharmacy_1 = Pharmacy(
        name="Alpha Care Pharmacy",
        license_no="LIC-001",
        city="Mumbai",
        pincode="400001",
        lat=19.08,
        lng=72.88,
        is_active=True,
    )
    pharmacy_2 = Pharmacy(
        name="Beta Health Pharmacy",
        license_no="LIC-002",
        city="Mumbai",
        pincode="400001",
        lat=19.085,
        lng=72.885,
        is_active=True,
    )
    pharmacy_far = Pharmacy(
        name="Faraway Pharmacy",
        license_no="LIC-003",
        city="Pune",
        pincode="411001",
        lat=19.30,
        lng=73.10,
        is_active=True,
    )
    med_1 = MedicineMaster(
        brand_name="Amoxil 500",
        generic_name="Amoxicillin",
        salt_composition="Amoxicillin 500 mg",
        salt_composition_canonical="amoxicillin",
        strength="500 mg",
        dosage_form="capsule",
        pack_size="10 capsules",
    )
    med_2 = MedicineMaster(
        brand_name="Dolo 650",
        generic_name="Paracetamol",
        salt_composition="Paracetamol 650 mg",
        salt_composition_canonical="paracetamol",
        strength="650 mg",
        dosage_form="tablet",
        pack_size="15 tablets",
    )
    db_session.add_all([pharmacy_1, pharmacy_2, pharmacy_far, med_1, med_2])
    db_session.flush()

    supplier = Supplier(
        pharmacy_id=pharmacy_1.id,
        name="MedSupply Co",
        lead_time_days=4,
        min_order_quantity=30,
    )
    db_session.add(supplier)

    batch_1 = StockBatch(
        pharmacy_id=pharmacy_1.id,
        medicine_id=med_1.id,
        batch_no="BATCH-A1",
        quantity=50,
        expiry_date=date.today() + timedelta(days=180),
        is_quarantined=False,
    )
    batch_2 = StockBatch(
        pharmacy_id=pharmacy_2.id,
        medicine_id=med_1.id,
        batch_no="BATCH-B1",
        quantity=100,
        expiry_date=date.today() + timedelta(days=120),
        is_quarantined=False,
    )
    db_session.add_all([batch_1, batch_2])
    db_session.commit()

    return {
        "pharmacy_1": pharmacy_1,
        "pharmacy_2": pharmacy_2,
        "pharmacy_far": pharmacy_far,
        "med_1": med_1,
        "med_2": med_2,
        "supplier": supplier,
        "batch_1": batch_1,
        "batch_2": batch_2,
        "headers_1": {"Authorization": f"Bearer {create_access_token(pharmacy_1.id)}"},
        "headers_2": {"Authorization": f"Bearer {create_access_token(pharmacy_2.id)}"},
        "headers_far": {"Authorization": f"Bearer {create_access_token(pharmacy_far.id)}"},
    }
