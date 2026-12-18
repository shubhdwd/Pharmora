from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.entities import MedicineMaster, SearchEvent


def test_frontend_missing_features_end_to_end(client: TestClient, db_session: Session):
    # 1. OTP send & verify (pharmacy portal -> provisions Shree Medico + returns JWT & pharmacy_id)
    r = client.post("/api/v1/auth/otp/send", json={"email": "rajesh@shreemedico.in"})
    assert r.status_code == 200
    assert r.json()["ok"] is True

    r_bad = client.post(
        "/api/v1/auth/otp/verify",
        json={"email": "rajesh@shreemedico.in", "otp": "000000", "portal": "pharmacy"},
    )
    assert r_bad.status_code == 200
    assert r_bad.json()["ok"] is False

    r_ok = client.post(
        "/api/v1/auth/otp/verify",
        json={"email": "rajesh@shreemedico.in", "otp": "123456", "portal": "pharmacy"},
    )
    assert r_ok.status_code == 200
    auth_data = r_ok.json()
    assert auth_data["ok"] is True
    assert auth_data["access_token"]
    pid = auth_data["pharmacy_id"]
    headers = {"Authorization": f"Bearer {auth_data['access_token']}", "X-Pharmacy-Id": pid}

    # 2. Pharmacy multi-step signup endpoint
    r_su = client.post(
        "/api/v1/auth/register-pharmacy",
        json={
            "shop_name": "Sai Medical Test",
            "owner_name": "Anita Joshi",
            "address": "Shop 2, Main Road",
            "pincode": "421301",
            "area": "Kalyan West",
            "city": "Kalyan",
            "state": "Maharashtra",
            "license_no": "MH-TST-2026-01",
            "email": "anita.signup@test.in",
            "phone": "9820012345",
            "password": "Password@123",
        },
    )
    assert r_su.status_code == 201
    su_body = r_su.json()
    assert su_body["access_token"]
    assert su_body["pharmacy_id"]

    # 3. Geo resolver
    r_geo = client.get("/api/v1/geo/resolve?q=421301")
    assert r_geo.status_code == 200
    assert "Kalyan" in r_geo.json()["label"]

    # 4. Seed medicines + search events into isolated db_session
    m1 = MedicineMaster(
        id="m-fe-01",
        brand_name="DoloTest 650",
        generic_name="Paracetamol",
        salt_composition="Paracetamol",
        salt_composition_canonical="paracetamol",
        strength="650 mg",
        dosage_form="tablet",
        category="Fever & pain",
        manufacturer="Micro Labs",
        unit_cost=30.0,
        barcode="8901999001",
        criticality="CRITICAL",
        restricted_substitution=False,
    )
    m2 = MedicineMaster(
        id="m-fe-02",
        brand_name="CalpolTest 650",
        generic_name="Paracetamol",
        salt_composition="Paracetamol",
        salt_composition_canonical="paracetamol",
        strength="650 mg",
        dosage_form="tablet",
        category="Fever & pain",
        manufacturer="GSK",
        unit_cost=32.0,
        barcode="8901999002",
        criticality="NORMAL",
        restricted_substitution=False,
    )
    db_session.add_all([m1, m2])
    db_session.flush()
    for idx in range(4):
        db_session.add(
            SearchEvent(
                anon_id=f"anon-fe-{idx}",
                medicine_id="m-fe-01",
                area_cell="19.24:73.13",
                radius_km=5.0,
                source="PATIENT_APP",
                found=False,
            )
        )
    db_session.commit()

    # 5. Medicines endpoints: critical filter, single get, barcode scan
    r_crit = client.get("/api/v1/medicines?critical=true")
    assert r_crit.status_code == 200
    assert any(m["id"] == "m-fe-01" for m in r_crit.json())

    r_single = client.get("/api/v1/medicines/m-fe-01")
    assert r_single.status_code == 200
    assert r_single.json()["barcode"] == "8901999001"

    r_scan = client.post(
        "/api/v1/medicines/barcode-scan",
        json={"barcode": "8901999001", "pharmacy_id": pid},
    )
    assert r_scan.status_code == 200
    assert r_scan.json()["medicine"]["id"] == "m-fe-01"

    # 6. Import batches + adjust batch quantity + settings + sync-now
    exp_future = (date.today() + timedelta(days=120)).isoformat()
    r_imp = client.post(
        f"/api/v1/pharmacies/{pid}/stock/import-batches",
        headers=headers,
        json={
            "source_file": "fe-test.csv",
            "batches": [
                {"medicine_id": "m-fe-01", "batch_no": "FE100", "quantity": 25, "expiry": exp_future},
                {"medicine_id": "m-fe-02", "batch_no": "FE200", "quantity": 40, "expiry": exp_future},
            ],
        },
    )
    assert r_imp.status_code == 200
    imp_data = r_imp.json()
    assert imp_data["accepted"] == 2
    batch_id = imp_data["batches"][0]["id"]

    r_adj = client.patch(
        f"/api/v1/pharmacies/{pid}/batches/{batch_id}",
        headers=headers,
        json={"quantity": 20},
    )
    assert r_adj.status_code == 200
    assert r_adj.json()["quantity"] == 20

    r_set_get = client.get(f"/api/v1/pharmacies/{pid}/settings", headers=headers)
    assert r_set_get.status_code == 200
    r_set_patch = client.patch(
        f"/api/v1/pharmacies/{pid}/settings",
        headers=headers,
        json={"schedule": "daily", "pharmacyName": "Shree Medico Updated"},
    )
    assert r_set_patch.status_code == 200
    assert r_set_patch.json()["schedule"] == "daily"

    r_sync = client.post("/api/v1/ingest/sync-now", headers=headers, json={"pharmacy_id": pid})
    assert r_sync.status_code == 200
    assert r_sync.json()["status"] == "success"

    # 7. Substitutes & substitute analytics
    r_sub = client.get("/api/v1/medicines/m-fe-01/substitutes?lat=19.2403&lng=73.1305&radius_km=8")
    assert r_sub.status_code == 200
    sub_body = r_sub.json()
    assert sub_body["restricted"] is False
    assert any(o["medicine"]["id"] == "m-fe-02" for o in sub_body["options"])

    r_sub_log = client.post(
        "/api/v1/analytics/substitutes",
        json={"medicine_id": "m-fe-01", "action": "chosen", "anon_id": "anon-test-1"},
    )
    assert r_sub_log.status_code == 200

    # 8. Forecasts, Dashboard Overview, Area Map
    r_flist = client.get("/api/v1/forecasts?horizon=7", headers=headers)
    assert r_flist.status_code == 200
    assert len(r_flist.json()) >= 2

    r_fdet = client.get("/api/v1/forecasts/m-fe-01?horizon=30", headers=headers)
    assert r_fdet.status_code == 200
    fdet = r_fdet.json()
    assert "series" in fdet and "backtest" in fdet

    r_ov = client.get("/api/v1/dashboard/overview", headers=headers)
    assert r_ov.status_code == 200
    ov = r_ov.json()
    assert "kpis" in ov and "sync" in ov and "forecastSeries" in ov

    r_map = client.get("/api/v1/dashboard/area-map?medicine_id=m-fe-01", headers=headers)
    assert r_map.status_code == 200
    assert "self" in r_map.json() and "pharmacies" in r_map.json()

    # 9. Multi-item patient reservation + 'ready' status + fulfill FEFO deduction
    r_res = client.post(
        "/reservations",
        json={
            "pharmacy_id": pid,
            "anonymous_patient_id": "anon-patient-multi",
            "pickup_window_mins": 60,
            "items": [
                {"medicine_id": "m-fe-01", "name": "DoloTest 650", "qty": 3},
                {"medicine_id": "m-fe-02", "name": "CalpolTest 650", "qty": 2},
            ],
        },
    )
    assert r_res.status_code == 201
    res_id = r_res.json()["id"]
    assert len(r_res.json()["items_json"]) == 2

    assert client.patch(f"/reservations/{res_id}/confirm", headers=headers).status_code == 200
    r_ready = client.patch(f"/reservations/{res_id}/ready", headers=headers)
    assert r_ready.status_code == 200
    assert r_ready.json()["status"] == "ready"

    r_ful = client.patch(f"/reservations/{res_id}/fulfill", headers=headers)
    assert r_ful.status_code == 200
    assert r_ful.json()["status"] == "fulfilled"

    # 10. Notify GET subscription list
    r_sub_n = client.post(
        "/notify",
        json={
            "anonymous_user_id": "anon-sub-list",
            "medicine_id": "m-fe-01",
            "area_code": "19.24:73.13",
        },
    )
    assert r_sub_n.status_code == 201
    r_sub_list = client.get("/notify?anonymous_user_id=anon-sub-list")
    assert r_sub_list.status_code == 200
    assert len(r_sub_list.json()) == 1


def test_pharmacy_create_new_medicine_and_add_stock(client: TestClient, db_session: Session):
    r_ok = client.post(
        "/api/v1/auth/otp/verify",
        json={"email": "rajesh@shreemedico.in", "otp": "123456", "portal": "pharmacy"},
    )
    assert r_ok.status_code == 200
    auth_data = r_ok.json()
    pid = auth_data["pharmacy_id"]
    headers = {"Authorization": f"Bearer {auth_data['access_token']}", "X-Pharmacy-Id": pid}

    r_med = client.post(
        "/api/v1/medicines",
        headers=headers,
        json={
            "brand_name": "Dolo 1000 Custom",
            "generic_name": "Paracetamol",
            "salt_composition": "Paracetamol",
            "strength": "1000 mg",
            "dosage_form": "tablet",
            "category": "Fever & pain",
            "manufacturer": "Micro Labs",
            "criticality": "NORMAL",
            "restricted_substitution": False,
        },
    )
    assert r_med.status_code == 201, r_med.text
    med_id = r_med.json()["id"]

    exp = (date.today() + timedelta(days=365)).isoformat()
    r_add = client.post(
        f"/api/v1/pharmacies/{pid}/stock/manual",
        headers=headers,
        json={
            "medicine_id": med_id,
            "batch_no": "NEW900",
            "quantity": 35,
            "expiry_date": exp,
        },
    )
    assert r_add.status_code == 200, r_add.text

    r_fc = client.get("/api/v1/forecasts?horizon=7", headers=headers)
    assert r_fc.status_code == 200
    rows = [x["row"] for x in r_fc.json()]
    hit = next((r for r in rows if r["medicine"]["id"] == med_id), None)
    assert hit is not None
    assert hit["totalQty"] == 35
    assert hit["batches"][0]["batchNo"] == "NEW900"

