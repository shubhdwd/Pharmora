from fastapi.testclient import TestClient


def _register_and_login(client: TestClient, email: str, role: str) -> dict[str, str]:
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123",
            "full_name": "CSV Tester",
            "role": role,
        },
    )
    assert r.status_code == 201, r.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123"},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_csv_ingest_billing_formats_sales_ledger_and_suppliers(
    client: TestClient,
) -> None:
    admin_h = _register_and_login(client, "csv.admin@example.com", "ADMIN")
    owner_h = _register_and_login(client, "csv.owner@example.com", "PHARMACY_OWNER")

    med = client.post(
        "/api/v1/medicines",
        json={
            "brand_name": "Dolo 650",
            "generic_name": "Paracetamol",
            "salt_composition": "Paracetamol",
            "strength": "650 mg",
            "dosage_form": "tablet",
            "pack_size": "15 tablets",
        },
        headers=admin_h,
    ).json()

    ph = client.post(
        "/api/v1/pharmacies",
        json={"name": "CSV Pharmacy", "city": "Thane", "lat": 19.21, "lng": 72.97},
        headers=owner_h,
    ).json()
    pid = ph["id"]
    api_key = client.post(
        f"/api/v1/pharmacies/{pid}/connector-key", headers=owner_h
    ).json()["api_key"]

    # BillingA CSV format via X-API-Key
    billing_a = (
        b"ITEM_DESC,BATCH_NO,BAL_QTY,EXP_DT,SALE_QTY,BILL_DT\n"
        b"DOLO 650 TAB 15'S,DL2601,84,12-10-27,14,18-12-26\n"
    )
    r_a = client.post(
        "/api/v1/ingest/csv",
        headers={"X-API-Key": api_key},
        files={"file": ("billing_a.csv", billing_a, "text/csv")},
    )
    assert r_a.status_code == 200, r_a.text
    assert r_a.json()["accepted_rows"] == 1
    assert r_a.json()["duplicate"] is False

    # Duplicate CSV rejected idempotently
    r_dup = client.post(
        "/api/v1/ingest/csv",
        headers={"X-API-Key": api_key},
        files={"file": ("billing_a.csv", billing_a, "text/csv")},
    )
    assert r_dup.status_code == 200
    assert r_dup.json()["duplicate"] is True

    # BillingB CSV format via Bearer JWT
    billing_b = (
        b"Product Name,Batch,CurrentStock,Expiry,UnitsSold,Date\n"
        b"Dolo 650 mg Tablet (15s),DL2602,30,2027/11/10,6,2026/12/18\n"
    )
    r_b = client.post(
        "/api/v1/ingest/csv",
        headers=owner_h,
        data={"pharmacy_id": pid},
        files={"file": ("billing_b.csv", billing_b, "text/csv")},
    )
    assert r_b.status_code == 200, r_b.text
    assert r_b.json()["accepted_rows"] == 1

    # StockTransaction ledger populated
    tx_resp = client.get(f"/api/v1/pharmacies/{pid}/transactions", headers=owner_h)
    assert tx_resp.status_code == 200
    assert tx_resp.json()["total"] == 2
    assert tx_resp.json()["items"][0]["transaction_type"] == "INGEST_SYNC"

    # Sales history populated
    sales_resp = client.get(
        f"/api/v1/pharmacies/{pid}/sales?medicine_id={med['id']}&days=365",
        headers=owner_h,
    )
    assert sales_resp.status_code == 200
    assert sales_resp.json()["total"] >= 1
    assert len(sales_resp.json()["daily_totals"]) >= 1

    # Suppliers CRUD
    sup_create = client.post(
        "/suppliers",
        headers=owner_h,
        json={"name": "Apollo Wholesale", "lead_time_days": 2, "min_order_quantity": 20},
    )
    assert sup_create.status_code == 201
    sup_list = client.get("/suppliers", headers=owner_h)
    assert sup_list.status_code == 200
    assert sup_list.json()["total"] == 1
