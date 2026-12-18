from datetime import datetime, timezone
from fastapi.testclient import TestClient


def _register_and_login(client: TestClient, email: str, role: str) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123",
            "full_name": "Coverage Tester",
            "role": role,
        },
    )
    assert reg.status_code == 201, reg.text
    uid = reg.json()["id"]
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123"},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}, uid


def test_p0_multi_pharmacy_holds_notifications_insights_and_remaining_endpoints(
    client: TestClient,
) -> None:
    admin_h, _ = _register_and_login(client, "cov.admin@example.com", "ADMIN")
    owner_h, _ = _register_and_login(client, "cov.owner@example.com", "PHARMACY_OWNER")
    staff_h, staff_id = _register_and_login(client, "cov.staff@example.com", "PHARMACY_STAFF")

    # Root & /health & /auth/me
    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/auth/me", headers=owner_h).status_code == 200

    # Create two pharmacies for the same owner
    ph1 = client.post(
        "/api/v1/pharmacies",
        json={"name": "Multi Ph 1", "city": "Kalyan", "pincode": "421301", "lat": 19.24, "lng": 73.13},
        headers=owner_h,
    ).json()
    ph2 = client.post(
        "/api/v1/pharmacies",
        json={"name": "Multi Ph 2", "city": "Kalyan", "pincode": "421301", "lat": 19.241, "lng": 73.131},
        headers=owner_h,
    ).json()

    # List & patch pharmacies + link staff user
    assert len(client.get("/api/v1/pharmacies", headers=owner_h).json()) == 2
    assert (
        client.patch(
            f"/api/v1/pharmacies/{ph2['id']}",
            json={"phone": "9876543210"},
            headers=owner_h,
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/pharmacies/{ph1['id']}/users",
            json={"user_id": staff_id, "role": "PHARMACY_STAFF"},
            headers=owner_h,
        ).status_code
        == 201
    )
    # Staff cannot switch to ph2 via X-Pharmacy-Id
    assert (
        client.get("/alerts", headers={**staff_h, "X-Pharmacy-Id": ph2["id"]}).status_code
        == 403
    )

    # Seed two medicines: med_in (stocked at ph1) and med_out (out of stock)
    med_in = client.post(
        "/api/v1/medicines",
        json={
            "brand_name": "Metformin 500",
            "generic_name": "Metformin",
            "salt_composition": "Metformin",
            "strength": "500 mg",
            "dosage_form": "tablet",
            "pack_size": "20 tablets",
        },
        headers=admin_h,
    ).json()
    med_out = client.post(
        "/api/v1/medicines",
        json={
            "brand_name": "Telma 40",
            "generic_name": "Telmisartan",
            "salt_composition": "Telmisartan",
            "strength": "40 mg",
            "dosage_form": "tablet",
            "pack_size": "15 tablets",
        },
        headers=admin_h,
    ).json()

    assert len(client.get("/api/v1/medicines", headers=owner_h).json()) == 2
    assert (
        client.post(
            "/api/v1/medicines/aliases",
            json={"alias_text": "Glycomet 500", "medicine_id": med_in["id"]},
            headers=owner_h,
        ).status_code
        == 201
    )

    # Subscribe for back-in-stock on med_in at ph2's area before restocking
    sub = client.post(
        "/notify",
        json={
            "anonymous_user_id": "anon-restock-user",
            "medicine_id": med_in["id"],
            "area_code": "421301",
        },
    )
    assert sub.status_code == 201

    # Manual stock update on ph1 triggers notification immediately (P0 #3)
    upd = client.post(
        f"/api/v1/pharmacies/{ph1['id']}/stock/manual",
        json={"medicine_id": med_in["id"], "quantity": 10, "batch_no": "M-1"},
        headers=owner_h,
    )
    assert upd.status_code == 200
    notifs = client.get("/notifications?anonymous_user_id=anon-restock-user").json()
    assert notifs["total"] == 1

    # Owner switches to ph2 via X-Pharmacy-Id and creates an alert on ph2 (P0 #1)
    al2 = client.post(
        "/alerts",
        headers={**owner_h, "X-Pharmacy-Id": ph2["id"]},
        json={
            "medicine_id": med_out["id"],
            "alert_type": "shortage",
            "risk_level": "medium",
            "reason": "Zero stock at ph2",
        },
    )
    assert al2.status_code == 201
    assert al2.json()["pharmacy_id"] == ph2["id"]
    al2_id = al2.json()["id"]
    assert (
        client.get(f"/alerts/{al2_id}", headers={**owner_h, "X-Pharmacy-Id": ph2["id"]}).status_code
        == 200
    )
    assert (
        client.patch(
            f"/alerts/{al2_id}/dismiss",
            headers={**owner_h, "X-Pharmacy-Id": ph2["id"]},
        ).status_code
        == 200
    )

    # Reservation hold reduces Dev 1 /search & /inventory stock (P0 #2) + fulfill deducts physical stock
    r_hold = client.post(
        "/reservations",
        json={
            "pharmacy_id": ph1["id"],
            "medicine_id": med_in["id"],
            "anonymous_patient_id": "anon-hold-check",
            "quantity": 10,
        },
    ).json()
    assert (
        client.patch(
            f"/reservations/{r_hold['id']}/confirm",
            headers={**owner_h, "X-Pharmacy-Id": ph1["id"]},
            json={"hold_hours": 6},
        ).status_code
        == 200
    )

    # Multi-item search: med_in now OUT_OF_STOCK (all 10 units held), med_out OUT_OF_STOCK
    for i in range(3):
        s_resp = client.post(
            "/api/v1/search",
            json={
                "anon_id": f"anon-multi-{i}",
                "lat": 19.24,
                "lng": 73.13,
                "radius_km": 5,
                "items": [{"medicine_id": med_in["id"]}, {"medicine_id": med_out["id"]}],
            },
        )
        assert s_resp.status_code == 200
    ph1_items = {
        it["medicine_id"]: it
        for it in s_resp.json()["results"][0]["items"]
    }
    assert ph1_items[med_in["id"]]["status"] == "OUT_OF_STOCK"

    # Inventory shows physical=10, reserved=10, total=0
    inv = client.get(f"/api/v1/pharmacies/{ph1['id']}/inventory", headers=owner_h).json()
    assert inv["items"][0]["total_quantity"] == 0
    assert inv["items"][0]["reserved_quantity"] == 10

    # Fulfill reservation deducts physical stock and writes RESERVATION_FULFILLED ledger entry
    fulfill = client.patch(
        f"/reservations/{r_hold['id']}/fulfill",
        headers={**owner_h, "X-Pharmacy-Id": ph1["id"]},
    )
    assert fulfill.status_code == 200
    assert fulfill.json()["status"] == "fulfilled"
    assert fulfill.json()["fulfilled_at"] is not None
    txs = client.get(f"/api/v1/pharmacies/{ph1['id']}/transactions", headers=owner_h).json()
    assert any(t["transaction_type"] == "RESERVATION_FULFILLED" for t in txs["items"])

    # Per-medicine SearchEvent.found in multi-item search: restore med_in and search [med_in, med_out] 3x
    client.post(
        f"/api/v1/pharmacies/{ph1['id']}/stock/manual",
        json={"medicine_id": med_in["id"], "quantity": 20, "batch_no": "M-2"},
        headers=owner_h,
    )
    for i in range(3):
        client.post(
            "/api/v1/search",
            json={
                "anon_id": f"anon-permed-{i}",
                "lat": 19.24,
                "lng": 73.13,
                "radius_km": 5,
                "items": [{"medicine_id": med_in["id"]}, {"medicine_id": med_out["id"]}],
            },
        )
    insights = client.get("/insights/unmet-demand", headers=owner_h).json()
    unmet_ids = {it["medicine_id"] for it in insights["items"]}
    assert med_out["id"] in unmet_ids

    # Remaining endpoints: reservation list/reject/cancel, reorder list/reject, match-review, ingest status, audit, surplus requests
    r_rej = client.post(
        "/reservations",
        json={
            "pharmacy_id": ph1["id"],
            "medicine_id": med_in["id"],
            "anonymous_patient_id": "anon-rej-pat",
            "quantity": 2,
        },
    ).json()
    assert (
        client.patch(
            f"/reservations/{r_rej['id']}/reject",
            headers={**owner_h, "X-Pharmacy-Id": ph1["id"]},
        ).status_code
        == 200
    )
    r_can = client.post(
        "/reservations",
        json={
            "pharmacy_id": ph1["id"],
            "medicine_id": med_in["id"],
            "anonymous_patient_id": "anon-can-pat",
            "quantity": 2,
        },
    ).json()
    assert (
        client.patch(
            f"/reservations/{r_can['id']}/cancel?anonymous_patient_id=anon-can-pat"
        ).status_code
        == 200
    )
    assert client.get("/reservations?anonymous_patient_id=anon-can-pat").json()["total"] == 1

    # Reorder list & reject
    reord = client.post(
        "/reorder/generate",
        headers={**owner_h, "X-Pharmacy-Id": ph1["id"]},
        json={"medicine_id": med_in["id"], "daily_demand_estimate": 5.0},
    ).json()
    assert client.get("/reorder", headers={**owner_h, "X-Pharmacy-Id": ph1["id"]}).json()["total"] == 1
    assert (
        client.get(
            f"/reorder/{reord['id']}",
            headers={**owner_h, "X-Pharmacy-Id": ph1["id"]},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/reorder/{reord['id']}/reject",
            headers={**owner_h, "X-Pharmacy-Id": ph1["id"]},
        ).status_code
        == 200
    )

    # Match review confirm, ingest status, audit log, surplus requests, cancelled surplus hidden from others
    key1 = client.post(f"/api/v1/pharmacies/{ph1['id']}/connector-key", headers=owner_h).json()["api_key"]
    client.post(
        "/api/v1/ingest/batch",
        headers={"X-API-Key": key1},
        json={
            "file_hash": "hash-review-cov",
            "rows": [
                {
                    "row_id": "1",
                    "medicine_name": "Completely Unknown Drug XYZ",
                    "batch_no": "B1",
                    "quantity": 5,
                    "recorded_at": datetime.now(timezone.utc).isoformat(),
                }
            ],
        },
    )
    assert len(client.get("/api/v1/ingest/status", headers={"X-API-Key": key1}).json()) == 1
    assert len(client.get(f"/api/v1/ingest/status/pharmacy/{ph1['id']}", headers=owner_h).json()) == 1
    reviews = client.get(
        f"/api/v1/medicines/match-review?status=UNMATCHED&pharmacy_id={ph1['id']}",
        headers=owner_h,
    ).json()
    assert len(reviews) == 1
    assert (
        client.post(
            f"/api/v1/medicines/match-review/{reviews[0]['id']}/confirm",
            json={"medicine_id": med_in["id"], "save_alias": True},
            headers=owner_h,
        ).status_code
        == 200
    )
    assert len(client.get(f"/api/v1/pharmacies/{ph1['id']}/audit", headers=owner_h).json()) >= 1
    assert client.get("/surplus/requests", headers=owner_h).json()["total"] == 0
