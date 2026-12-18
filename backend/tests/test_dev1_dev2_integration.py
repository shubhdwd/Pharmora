from fastapi.testclient import TestClient


def _register_and_login(client: TestClient, email: str, role: str) -> dict[str, str]:
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123",
            "full_name": "Integration Tester",
            "role": role,
        },
    )
    assert r.status_code == 201, r.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_dev1_jwt_works_across_dev2_endpoints(client: TestClient) -> None:
    admin_headers = _register_and_login(client, "int.admin@example.com", "ADMIN")
    owner_headers = _register_and_login(client, "int.owner@example.com", "PHARMACY_OWNER")

    # 1. Dev 1: Create pharmacy, medicine, and manual stock
    pharm_resp = client.post(
        "/api/v1/pharmacies",
        json={"name": "Unified Pharmacy", "city": "Thane", "lat": 19.21, "lng": 72.97},
        headers=owner_headers,
    )
    assert pharm_resp.status_code == 201, pharm_resp.text
    pharmacy_id = pharm_resp.json()["id"]

    med_resp = client.post(
        "/api/v1/medicines",
        json={
            "brand_name": "Azithral 500",
            "generic_name": "Azithromycin",
            "salt_composition": "Azithromycin",
            "strength": "500 mg",
            "dosage_form": "tablet",
            "pack_size": "5 tablets",
            "criticality": "NORMAL",
            "restricted_substitution": False,
        },
        headers=admin_headers,
    )
    assert med_resp.status_code == 201, med_resp.text
    medicine_id = med_resp.json()["id"]

    stock_resp = client.post(
        f"/api/v1/pharmacies/{pharmacy_id}/stock/manual",
        json={
            "medicine_id": medicine_id,
            "status": "IN_STOCK",
            "quantity": 25,
            "batch_no": "INT-B1",
        },
        headers=owner_headers,
    )
    assert stock_resp.status_code == 200, stock_resp.text

    # 2. Dev 2: Use Dev 1 owner JWT to create an alert
    alert_resp = client.post(
        "/alerts",
        headers=owner_headers,
        json={
            "medicine_id": medicine_id,
            "alert_type": "shortage",
            "risk_level": "medium",
            "reason": "Cross-module integration test alert",
        },
    )
    assert alert_resp.status_code == 201, alert_resp.text
    assert alert_resp.json()["pharmacy_id"] == pharmacy_id

    # 3. Dev 2: Use Dev 1 owner JWT to generate a reorder suggestion
    reorder_resp = client.post(
        "/reorder/generate",
        headers=owner_headers,
        json={
            "medicine_id": medicine_id,
            "review_period_days": 5,
            "daily_demand_estimate": 6.0,
            "safety_stock": 10,
        },
    )
    assert reorder_resp.status_code == 201, reorder_resp.text
    assert reorder_resp.json()["available_stock"] == 25
    assert reorder_resp.json()["pack_size"] == 5

    # 4. Dev 2: Patient reserves medicine and Dev 1 owner confirms hold
    res_resp = client.post(
        "/reservations",
        json={
            "pharmacy_id": pharmacy_id,
            "medicine_id": medicine_id,
            "anonymous_patient_id": "anon-int-patient",
            "quantity": 5,
        },
    )
    assert res_resp.status_code == 201, res_resp.text
    res_id = res_resp.json()["id"]

    conf_resp = client.patch(
        f"/reservations/{res_id}/confirm",
        headers=owner_headers,
        json={"hold_hours": 12},
    )
    assert conf_resp.status_code == 200, conf_resp.text
    assert conf_resp.json()["status"] == "confirmed"
