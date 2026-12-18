
from datetime import datetime, timedelta, timezone, date
from jose import jwt
from app.config import settings
from sqlalchemy.exc import IntegrityError
from app.models.entities import User


def register_and_login(client, email, role="PHARMACY_OWNER"):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": "StrongPass123", "full_name": "Test User", "role": role})
    assert r.status_code == 201, r.text
    r = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass123"})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_auth_and_pharmacy_rbac(client):
    owner = register_and_login(client, "owner@example.com", "PHARMACY_OWNER")
    other = register_and_login(client, "other@example.com", "PHARMACY_OWNER")
    p = client.post("/api/v1/pharmacies", json={"name":"Ph1","city":"Kalyan","lat":19.24,"lng":73.13}, headers=owner)
    assert p.status_code == 201
    pid = p.json()["id"]
    # owner can access
    r = client.get(f"/api/v1/pharmacies/{pid}", headers=owner)
    assert r.status_code == 200
    # other cannot
    r = client.get(f"/api/v1/pharmacies/{pid}", headers=other)
    assert r.status_code == 403


def seed_medicine(client, admin_headers):
    payload = {"brand_name":"Dolo 650","generic_name":"Paracetamol","salt_composition":"Paracetamol","strength":"650 mg","dosage_form":"tablet","pack_size":"15","criticality":"NORMAL","restricted_substitution":False}
    r = client.post("/api/v1/medicines", json=payload, headers=admin_headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_medicine_suggest_and_matching(client):
    admin = register_and_login(client, "admin@example.com", "ADMIN")
    med = seed_medicine(client, admin)
    r = client.get("/api/v1/medicines/suggest", params={"q":"dolo 650"})
    assert r.status_code == 200
    assert any(x["medicine_id"] == med["id"] for x in r.json())


def test_ingest_idempotency_and_inventory(client):
    admin = register_and_login(client, "admin2@example.com", "ADMIN")
    owner = register_and_login(client, "owner2@example.com", "PHARMACY_OWNER")
    med = seed_medicine(client, admin)
    p = client.post("/api/v1/pharmacies", json={"name":"Ph2","city":"Dombivli","lat":19.22,"lng":73.09}, headers=owner).json()
    key = client.post(f"/api/v1/pharmacies/{p['id']}/connector-key", headers=owner).json()["api_key"]
    now = datetime.now(timezone.utc)
    batch = {
        "file_hash": "hash-123",
        "source_file": "export.csv",
        "rows": [{
            "row_id":"1","medicine_name":"Dolo 650","salt":"Paracetamol","strength":"650 mg","form":"tablet",
            "batch_no":"B1","expiry_date":(date.today()+timedelta(days=365)).isoformat(),"quantity":40,
            "recorded_at": now.isoformat(),
            "daily_sales":[{"date": (date.today()-timedelta(days=1)).isoformat(), "units_sold": 5, "pharmacy_open": True, "stockout": False}]
        }]
    }
    r = client.post("/api/v1/ingest/batch", json=batch, headers={"X-API-Key": key})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["duplicate"] is False
    assert body["accepted_rows"] == 1

    # duplicate
    r2 = client.post("/api/v1/ingest/batch", json=batch, headers={"X-API-Key": key})
    assert r2.status_code == 200
    assert r2.json()["duplicate"] is True

    inv = client.get(f"/api/v1/pharmacies/{p['id']}/inventory", headers=owner)
    assert inv.status_code == 200
    items = inv.json()["items"]
    assert len(items) == 1
    assert items[0]["medicine_id"] == med["id"]
    assert items[0]["status"] in ("IN_STOCK","LOW_STOCK","OUT_OF_STOCK")


def test_uncertain_match_goes_to_review(client):
    admin = register_and_login(client, "admin3@example.com", "ADMIN")
    owner = register_and_login(client, "owner3@example.com", "PHARMACY_OWNER")
    # create two similar meds
    for name in ["Paracip 500", "Paracip 650"]:
        r = client.post("/api/v1/medicines", json={"brand_name":name,"generic_name":"Paracetamol","salt_composition":"Paracetamol","strength":name.split()[-1]+" mg","dosage_form":"tablet"}, headers=admin)
        assert r.status_code == 201
    p = client.post("/api/v1/pharmacies", json={"name":"Ph3","city":"Thane","lat":19.2,"lng":72.97}, headers=owner).json()
    key = client.post(f"/api/v1/pharmacies/{p['id']}/connector-key", headers=owner).json()["api_key"]
    now = datetime.now(timezone.utc)
    batch = {"file_hash":"hash-uncertain","rows":[{"row_id":"1","medicine_name":"Paracip","batch_no":"B9","quantity":10,"recorded_at":now.isoformat()}]}
    r = client.post("/api/v1/ingest/batch", json=batch, headers={"X-API-Key": key})
    assert r.status_code == 200
    body = r.json()
    # should not be silently auto-matched
    assert body["accepted_rows"] == 0
    assert (body["review_rows"] + body["unmatched_rows"]) >= 1


def test_search_feedback_and_substitution(client):
    admin = register_and_login(client, "admin4@example.com", "ADMIN")
    owner = register_and_login(client, "owner4@example.com", "PHARMACY_OWNER")
    med_a = client.post("/api/v1/medicines", json={"brand_name":"MedA","generic_name":"Amlo","salt_composition":"Amlodipine","strength":"5 mg","dosage_form":"tablet","restricted_substitution":False}, headers=admin).json()
    med_b = client.post("/api/v1/medicines", json={"brand_name":"MedB","generic_name":"Amlo","salt_composition":"Amlodipine","strength":"5 mg","dosage_form":"tablet","restricted_substitution":False}, headers=admin).json()
    p = client.post("/api/v1/pharmacies", json={"name":"Ph4","city":"Ulhasnagar","lat":19.22,"lng":73.15}, headers=owner).json()
    key = client.post(f"/api/v1/pharmacies/{p['id']}/connector-key", headers=owner).json()["api_key"]
    now = datetime.now(timezone.utc)
    # Ingest MedB in stock, MedA out of stock
    batch = {"file_hash":"hash-search","rows":[
        {"row_id":"1","medicine_name":"MedB","salt":"Amlodipine","strength":"5 mg","form":"tablet","batch_no":"B1","expiry_date":(date.today()+timedelta(days=200)).isoformat(),"quantity":20,"recorded_at":now.isoformat(),"daily_sales":[{"date":(date.today()-timedelta(days=1)).isoformat(),"units_sold":2,"pharmacy_open":True,"stockout":False}]},
        {"row_id":"2","medicine_name":"MedA","salt":"Amlodipine","strength":"5 mg","form":"tablet","batch_no":"B2","expiry_date":(date.today()+timedelta(days=200)).isoformat(),"quantity":0,"recorded_at":now.isoformat(),"daily_sales":[]}
    ]}
    r = client.post("/api/v1/ingest/batch", json=batch, headers={"X-API-Key": key})
    assert r.status_code == 200

    search = client.post("/api/v1/search", json={"anon_id":"anon-1","lat":19.221,"lng":73.151,"radius_km":5,"items":[{"medicine_id":med_a["id"]}]})
    assert search.status_code == 200, search.text

    body = search.json()
    assert body["results"]
    item = body["results"][0]["items"][0]
    assert item["status"] == "OUT_OF_STOCK"
    assert any(s["medicine_id"] == med_b["id"] for s in item["substitutes"])

    fb = client.post("/api/v1/feedback", json={"anon_id":"anon-1","pharmacy_id":p["id"],"medicine_id":med_a["id"],"available":False})
    assert fb.status_code == 201
    assert fb.json()["accepted"] is True


def test_invalid_jwt_and_missing_token(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401
    r = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.token.value"})
    assert r.status_code == 401


def test_cross_pharmacy_access_forbidden(client):
    owner1 = register_and_login(client, "owner-x1@example.com", "PHARMACY_OWNER")
    owner2 = register_and_login(client, "owner-x2@example.com", "PHARMACY_OWNER")
    p = client.post("/api/v1/pharmacies", json={"name":"PhX","city":"Kalyan","lat":19.24,"lng":73.13}, headers=owner1).json()
    r = client.get(f"/api/v1/pharmacies/{p['id']}/inventory", headers=owner2)
    assert r.status_code == 403
    r = client.get(f"/api/v1/pharmacies/{p['id']}/audit", headers=owner2)
    assert r.status_code == 403


def test_invalid_connector_key_and_missing_key(client):
    r = client.post("/api/v1/ingest/batch", json={"file_hash":"abcdefgh","rows":[]})
    assert r.status_code == 401
    r = client.post("/api/v1/ingest/batch", json={"file_hash":"abcdefgh","rows":[]}, headers={"X-API-Key":"bad-key"})
    assert r.status_code == 401


def test_manual_stock_validation_and_missing_fields(client):
    admin = register_and_login(client, "admin-val@example.com", "ADMIN")
    owner = register_and_login(client, "owner-val@example.com", "PHARMACY_OWNER")
    med = seed_medicine(client, admin)
    p = client.post("/api/v1/pharmacies", json={"name":"PhVal","city":"Kalyan","lat":19.24,"lng":73.13}, headers=owner).json()
    # missing medicine_id
    r = client.post(f"/api/v1/pharmacies/{p['id']}/stock/manual", json={"quantity": 1}, headers=owner)
    assert r.status_code == 400
    # invalid quantity
    r = client.post(f"/api/v1/pharmacies/{p['id']}/stock/manual", json={"medicine_id": med["id"], "quantity": -5}, headers=owner)
    assert r.status_code == 400


def test_invalid_ingest_payload_validation(client):
    admin = register_and_login(client, "admin-ing@example.com", "ADMIN")
    owner = register_and_login(client, "owner-ing@example.com", "PHARMACY_OWNER")
    seed_medicine(client, admin)
    p = client.post("/api/v1/pharmacies", json={"name":"PhIng","city":"Kalyan","lat":19.24,"lng":73.13}, headers=owner).json()
    key = client.post(f"/api/v1/pharmacies/{p['id']}/connector-key", headers=owner).json()["api_key"]
    # missing rows / invalid schema
    r = client.post("/api/v1/ingest/batch", json={"file_hash":"short"}, headers={"X-API-Key": key})
    assert r.status_code == 422
    # negative quantity
    bad = {"file_hash":"hashbad123","rows":[{"row_id":"1","medicine_name":"Dolo 650","batch_no":"B1","quantity":-1,"recorded_at":datetime.now(timezone.utc).isoformat()}]}
    r = client.post("/api/v1/ingest/batch", json=bad, headers={"X-API-Key": key})
    assert r.status_code == 422


def test_restricted_substitution_not_suggested(client):
    admin = register_and_login(client, "admin-rs@example.com", "ADMIN")
    owner = register_and_login(client, "owner-rs@example.com", "PHARMACY_OWNER")
    restricted = client.post("/api/v1/medicines", json={"brand_name":"InsuA","generic_name":"Insulin","salt_composition":"Insulin","strength":"100 IU/ml","dosage_form":"injection","restricted_substitution":True}, headers=admin).json()
    alt = client.post("/api/v1/medicines", json={"brand_name":"InsuB","generic_name":"Insulin","salt_composition":"Insulin","strength":"100 IU/ml","dosage_form":"injection","restricted_substitution":False}, headers=admin).json()
    p = client.post("/api/v1/pharmacies", json={"name":"PhRS","city":"Kalyan","lat":19.24,"lng":73.13}, headers=owner).json()
    key = client.post(f"/api/v1/pharmacies/{p['id']}/connector-key", headers=owner).json()["api_key"]
    now = datetime.now(timezone.utc)
    batch = {"file_hash":"hash-rs-1","rows":[
        {"row_id":"1","medicine_name":"InsuB","salt":"Insulin","strength":"100 IU/ml","form":"injection","batch_no":"B1","expiry_date":(date.today()+timedelta(days=200)).isoformat(),"quantity":10,"recorded_at":now.isoformat(),"daily_sales":[]},
        {"row_id":"2","medicine_name":"InsuA","salt":"Insulin","strength":"100 IU/ml","form":"injection","batch_no":"B2","expiry_date":(date.today()+timedelta(days=200)).isoformat(),"quantity":0,"recorded_at":now.isoformat(),"daily_sales":[]}
    ]}
    r = client.post("/api/v1/ingest/batch", json=batch, headers={"X-API-Key": key})
    assert r.status_code == 200
    search = client.post("/api/v1/search", json={"anon_id":"anon-rs","lat":19.24,"lng":73.13,"radius_km":5,"items":[{"medicine_id":restricted["id"]}]})
    assert search.status_code == 200
    item = search.json()["results"][0]["items"][0]
    assert item["status"] == "OUT_OF_STOCK"
    assert item["substitutes"] == []


def test_duplicate_manual_stock_upsert_is_idempotent_for_batch(client):
    admin = register_and_login(client, "admin-dup@example.com", "ADMIN")
    owner = register_and_login(client, "owner-dup@example.com", "PHARMACY_OWNER")
    med = seed_medicine(client, admin)
    p = client.post("/api/v1/pharmacies", json={"name":"PhDup","city":"Kalyan","lat":19.24,"lng":73.13}, headers=owner).json()
    payload = {"medicine_id": med["id"], "status":"IN_STOCK", "quantity": 5, "batch_no":"SAME"}
    r1 = client.post(f"/api/v1/pharmacies/{p['id']}/stock/manual", json=payload, headers=owner)
    r2 = client.post(f"/api/v1/pharmacies/{p['id']}/stock/manual", json={**payload, "quantity": 9}, headers=owner)
    assert r1.status_code == 200
    assert r2.status_code == 200
    inv = client.get(f"/api/v1/pharmacies/{p['id']}/inventory", headers=owner).json()
    item = [i for i in inv["items"] if i["medicine_id"] == med["id"]][0]
    assert item["total_quantity"] == 9
    assert len(item["batches"]) == 1


def test_expired_jwt_rejected(client):
    expired = jwt.encode({"sub":"fake","role":"ADMIN","exp": datetime.now(timezone.utc) - timedelta(minutes=5)}, settings.secret_key, algorithm=settings.algorithm)
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401


def test_medicine_matching_edge_case_ambiguous_review(client):
    admin = register_and_login(client, "admin-match@example.com", "ADMIN")
    owner = register_and_login(client, "owner-match@example.com", "PHARMACY_OWNER")
    for name, strength in [("Paracip 500","500 mg"), ("Paracip 650","650 mg")]:
        rr = client.post("/api/v1/medicines", json={"brand_name":name,"generic_name":"Paracetamol","salt_composition":"Paracetamol","strength":strength,"dosage_form":"tablet"}, headers=admin)
        assert rr.status_code == 201
    p = client.post("/api/v1/pharmacies", json={"name":"PhMatch","city":"Kalyan","lat":19.24,"lng":73.13}, headers=owner).json()
    key = client.post(f"/api/v1/pharmacies/{p['id']}/connector-key", headers=owner).json()["api_key"]
    batch = {"file_hash":"hash-ambig-1","rows":[{"row_id":"1","medicine_name":"Paracip","batch_no":"B1","quantity":1,"recorded_at":datetime.now(timezone.utc).isoformat()}]}
    r = client.post("/api/v1/ingest/batch", json=batch, headers={"X-API-Key": key})
    assert r.status_code == 200
    b = r.json()
    assert b["accepted_rows"] == 0
    assert (b["review_rows"] + b["unmatched_rows"]) >= 1


def test_db_unique_constraint_user_email(db_session):
    db_session.add(User(email="dup@example.com", password_hash="x", full_name="A B", role="PHARMACY_OWNER"))
    db_session.commit()
    db_session.add(User(email="dup@example.com", password_hash="y", full_name="C D", role="PHARMACY_OWNER"))
    try:
        db_session.commit()
        assert False, "expected integrity error"
    except IntegrityError:
        db_session.rollback()
