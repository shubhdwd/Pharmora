from __future__ import annotations

from datetime import date, timedelta
import io
from pathlib import Path
import sys

from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.config import settings
from app.core.auth import create_access_token
from app.models.alert import Alert
from app.models.base import MedicineMaster, Pharmacy, SalesDaily, Supplier
from app.models.entities import MedicineAlias, PharmacyApiKey, PharmacyUser, User
from app.services import ml_forecaster
from app.utils.security import create_access_token as create_user_token, generate_api_key, hash_api_key, hash_password


def _make_xlsx_bytes(rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_ml_xgb_model_loaded_and_served_in_forecasts(client, db_session: Session):
    status = ml_forecaster.model_status()
    assert status["available"] is True
    assert status["version"] == "m1_xgb_v1"

    ph = Pharmacy(
        id="ph-ml-1",
        name="ML Test Pharmacy",
        license_no="LIC-ML-1",
        city="Raipur",
        lat=21.25,
        lng=81.63,
        is_active=True,
    )
    user = User(
        id="u-ml-1",
        email="ml@test.in",
        full_name="ML Owner",
        password_hash=hash_password("Pass123!"),
        role="PHARMACY_OWNER",
    )
    med = MedicineMaster(
        id="med-ml-1",
        brand_name="Dolo 650",
        generic_name="Paracetamol",
        salt_composition="Paracetamol 650 mg",
        salt_composition_canonical="paracetamol",
        strength="650 mg",
        dosage_form="Tablet",
        pack_size="15",
        category="Fever & pain",
    )
    db_session.add_all([ph, user, med])
    db_session.flush()
    db_session.add(PharmacyUser(pharmacy_id=ph.id, user_id=user.id, role="OWNER"))

    today = date.today()
    for d in range(1, 75):
        db_session.add(
            SalesDaily(
                pharmacy_id=ph.id,
                medicine_id=med.id,
                sale_date=today - timedelta(days=d),
                units_sold=10 + (d % 5),
                open_flag=True,
                stockout_flag=False,
            )
        )
    db_session.commit()

    headers = {"Authorization": f"Bearer {create_user_token(subject=user.id, role=user.role)}"}
    res = client.get("/forecasts?horizon=7", headers=headers)
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 1
    fc = items[0]["forecast"]
    assert fc["model"]["tier"] in ("xgb_global", "xgb_fallback_ma")
    assert fc["lower"] <= fc["expected"] <= fc["upper"]


def test_xlsx_ingest_auto_creates_shortage_and_expiry_alerts(client, db_session: Session):
    ph = Pharmacy(
        id="ph-xlsx-1",
        name="XLSX Pharmacy",
        license_no="LIC-XLSX-1",
        city="Raipur",
        lat=21.25,
        lng=81.63,
        is_active=True,
    )
    m_short = MedicineMaster(
        id="med-x1",
        brand_name="Azithral 500",
        salt_composition="Azithromycin",
        salt_composition_canonical="azithromycin",
        strength="500 mg",
        dosage_form="Tablet",
        pack_size="5",
    )
    m_exp = MedicineMaster(
        id="med-x2",
        brand_name="Pan 40",
        salt_composition="Pantoprazole",
        salt_composition_canonical="pantoprazole",
        strength="40 mg",
        dosage_form="Tablet",
        pack_size="15",
    )
    raw_key = generate_api_key()
    db_session.add_all(
        [
            ph,
            m_short,
            m_exp,
            MedicineAlias(
                alias_text="Azithral 500",
                alias_normalized="azithral 500",
                medicine_id=m_short.id,
                source="SEED",
                confirmed=True,
            ),
            MedicineAlias(
                alias_text="Pan 40",
                alias_normalized="pan 40",
                medicine_id=m_exp.id,
                source="SEED",
                confirmed=True,
            ),
            Supplier(
                id="sup-x1",
                pharmacy_id=ph.id,
                name="Dist X",
                lead_time_days=5,
                min_order_quantity=10,
            ),
            PharmacyApiKey(
                pharmacy_id=ph.id,
                key_hash=hash_api_key(raw_key),
                label="Agent",
                is_active=True,
            ),
        ]
    )
    today = date.today()
    for d in range(1, 15):
        db_session.add(
            SalesDaily(
                pharmacy_id=ph.id,
                medicine_id=m_short.id,
                sale_date=today - timedelta(days=d),
                units_sold=10,
                open_flag=True,
            )
        )
    db_session.commit()

    xlsx_bytes = _make_xlsx_bytes(
        [
            ["ITEM_DESC", "BATCH_NO", "BAL_QTY", "EXP_DT", "SALE_QTY"],
            ["Azithral 500", "AZ-01", 8, (today + timedelta(days=180)).isoformat(), 10],
            ["Pan 40", "PN-01", 40, (today + timedelta(days=20)).isoformat(), 1],
        ]
    )
    res = client.post(
        "/api/v1/ingest/csv",
        headers={"X-API-Key": raw_key},
        files={
            "file": (
                "stock.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert res.status_code == 200
    assert res.json()["accepted_rows"] == 2

    alerts = db_session.query(Alert).filter_by(pharmacy_id=ph.id).all()
    types = {a.alert_type for a in alerts}
    assert "shortage" in types
    assert "expiry" in types


def test_otp_production_gate_and_upload_limit(client):
    orig_env = settings.app_env
    orig_limit = settings.max_upload_bytes
    try:
        settings.app_env = "production"
        r_send = client.post("/api/v1/auth/otp/send", json={"email": "judge@pharmora.in"})
        assert r_send.status_code == 200
        assert "demo_otp" not in r_send.json()

        r_bad = client.post(
            "/api/v1/auth/otp/verify",
            json={"email": "judge@pharmora.in", "otp": "123456", "portal": "patient"},
        )
        assert r_bad.status_code == 200
        assert r_bad.json()["ok"] is False

        settings.max_upload_bytes = 32
        r_big = client.post(
            "/api/v1/prescriptions/upload",
            files={"file": ("rx.txt", b"X" * 100, "text/plain")},
        )
        assert r_big.status_code == 413
    finally:
        settings.app_env = orig_env
        settings.max_upload_bytes = orig_limit


def test_pharmacy_disconnect_revokes_keys_and_feedback_stats(client, db_session: Session):
    ph = Pharmacy(
        id="ph-disc-1",
        name="Disconnect Pharmacy",
        license_no="LIC-DISC-1",
        city="Raipur",
        lat=21.25,
        lng=81.63,
        consent_given=True,
        is_active=True,
    )
    user = User(
        id="u-disc-1",
        email="disc@test.in",
        full_name="Disc Owner",
        password_hash=hash_password("Pass123!"),
        role="PHARMACY_OWNER",
    )
    med = MedicineMaster(
        id="med-disc-1",
        brand_name="Crocin 650",
        salt_composition="Paracetamol",
        salt_composition_canonical="paracetamol",
        strength="650 mg",
        dosage_form="Tablet",
    )
    raw_key = generate_api_key()
    key = PharmacyApiKey(
        pharmacy_id=ph.id, key_hash=hash_api_key(raw_key), label="Agent", is_active=True
    )
    db_session.add_all([ph, user, med, key])
    db_session.flush()
    db_session.add(PharmacyUser(pharmacy_id=ph.id, user_id=user.id, role="OWNER"))
    db_session.commit()

    r1 = client.post(
        "/api/v1/feedback",
        json={"pharmacy_id": ph.id, "medicine_id": med.id, "available": True, "anon_id": "anon-1"},
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/v1/feedback",
        json={"pharmacy_id": ph.id, "medicine_id": med.id, "available": False, "anon_id": "anon-2"},
    )
    assert r2.status_code == 201

    headers = {"Authorization": f"Bearer {create_user_token(subject=user.id, role=user.role)}"}
    fb = client.get("/insights/feedback-stats?days=30", headers=headers)
    assert fb.status_code == 200
    assert fb.json()["yes"] == 1
    assert fb.json()["no"] == 1

    disc = client.post(f"/api/v1/pharmacies/{ph.id}/disconnect", headers=headers)
    assert disc.status_code == 200
    assert disc.json()["revoked_keys"] == 1
    assert disc.json()["consent_given"] is False
    db_session.refresh(ph)
    db_session.refresh(key)
    assert ph.consent_given is False
    assert key.is_active is False


def test_sync_agent_scan_deduplicates_files(tmp_path: Path, monkeypatch):
    root = str(Path(__file__).resolve().parents[2])
    if root not in sys.path:
        sys.path.insert(0, root)
    from sync_agent import agent

    export_dir = tmp_path / "exports"
    export_dir.mkdir()
    csv_file = export_dir / "marg_stock.csv"
    csv_file.write_text("ITEM_DESC,BAL_QTY\nDolo 650,25\n", encoding="utf-8")

    calls: list[str] = []

    def fake_upload(fp: Path, **_kwargs):
        calls.append(fp.name)
        return {"status": "PROCESSED", "accepted_rows": 1, "review_rows": 0}

    monkeypatch.setattr(agent, "upload_export_file", fake_upload)
    logger = agent.configure_logging(tmp_path / "agent.log")
    state_file = tmp_path / "state.json"

    first = agent.scan_and_sync(
        export_dir, api_url="http://127.0.0.1:8000", api_key="mnx_test", state_file=state_file, logger=logger
    )
    second = agent.scan_and_sync(
        export_dir, api_url="http://127.0.0.1:8000", api_key="mnx_test", state_file=state_file, logger=logger
    )
    assert first == {"uploaded": 1, "skipped": 0, "failed": 0}
    assert second == {"uploaded": 0, "skipped": 1, "failed": 0}
    assert calls == ["marg_stock.csv"]
