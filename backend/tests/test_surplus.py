from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.base import AuditLog, StockBatch


def test_surplus_listing_nearby_and_lifecycle(
    client: TestClient, seed_data: dict, db_session: Session
) -> None:
    headers_1 = seed_data["headers_1"]
    headers_2 = seed_data["headers_2"]
    headers_far = seed_data["headers_far"]
    med_1 = seed_data["med_1"]
    batch_1 = seed_data["batch_1"]

    create_resp = client.post(
        "/surplus",
        headers=headers_1,
        json={
            "medicine_id": med_1.id,
            "batch_id": batch_1.id,
            "available_quantity": 20,
            "notes": "Near-expiry surplus",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    listing = create_resp.json()
    listing_id = listing["id"]
    assert listing["available_quantity"] == 20
    assert listing["status"] == "available"

    own_resp = client.get("/surplus", headers=headers_1)
    assert own_resp.status_code == 200
    assert own_resp.json()["total"] == 1

    nearby_2 = client.get(f"/surplus/nearby?medicine_id={med_1.id}", headers=headers_2)
    assert nearby_2.status_code == 200
    assert nearby_2.json()["total"] == 1
    assert nearby_2.json()["items"][0]["id"] == listing_id
    assert nearby_2.json()["items"][0]["distance_km"] < 5.0

    nearby_far = client.get("/surplus/nearby", headers=headers_far)
    assert nearby_far.status_code == 200
    assert nearby_far.json()["total"] == 0

    self_req = client.post(
        f"/surplus/{listing_id}/request",
        headers=headers_1,
        json={"requested_quantity": 5},
    )
    assert self_req.status_code == 400

    req_resp = client.post(
        f"/surplus/{listing_id}/request",
        headers=headers_2,
        json={"requested_quantity": 12, "note": "Need urgently"},
    )
    assert req_resp.status_code == 201, req_resp.text
    request_id = req_resp.json()["id"]
    assert req_resp.json()["status"] == "requested"

    over_req = client.post(
        f"/surplus/{listing_id}/request",
        headers=headers_far,
        json={"requested_quantity": 10},
    )
    assert over_req.status_code == 409

    bad_accept = client.patch(
        f"/surplus/requests/{request_id}",
        headers=headers_2,
        json={"status": "accepted"},
    )
    assert bad_accept.status_code == 403

    acc = client.patch(
        f"/surplus/requests/{request_id}",
        headers=headers_1,
        json={"status": "accepted"},
    )
    assert acc.status_code == 200
    assert acc.json()["status"] == "accepted"

    comp = client.patch(
        f"/surplus/requests/{request_id}",
        headers=headers_1,
        json={"status": "completed"},
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    updated_listing = client.get(f"/surplus/{listing_id}", headers=headers_1).json()
    assert updated_listing["available_quantity"] == 8
    assert updated_listing["status"] == "partially_claimed"

    db_batch = db_session.get(StockBatch, batch_1.id)
    assert db_batch is not None
    assert db_batch.quantity == 50

    logs = db_session.scalars(
        select(AuditLog).where(AuditLog.entity_type == "surplus_request")
    ).all()
    assert {"surplus.request_created", "surplus.request_accepted", "surplus.request_completed"}.issubset(
        {l.action for l in logs}
    )


def test_surplus_update_and_cancel_isolation(client: TestClient, seed_data: dict) -> None:
    headers_1 = seed_data["headers_1"]
    headers_2 = seed_data["headers_2"]
    med_1 = seed_data["med_1"]
    batch_1 = seed_data["batch_1"]

    listing = client.post(
        "/surplus",
        headers=headers_1,
        json={
            "medicine_id": med_1.id,
            "batch_id": batch_1.id,
            "available_quantity": 10,
        },
    ).json()
    listing_id = listing["id"]

    assert (
        client.patch(
            f"/surplus/{listing_id}",
            headers=headers_2,
            json={"status": "cancelled"},
        ).status_code
        == 403
    )

    cancelled = client.patch(
        f"/surplus/{listing_id}",
        headers=headers_1,
        json={"status": "cancelled"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


def test_surplus_expiry_batch_cap_decline_cancel_and_shortage_matches(
    client: TestClient, seed_data: dict, db_session: Session
) -> None:
    headers_1 = seed_data["headers_1"]
    headers_2 = seed_data["headers_2"]
    pharmacy_2 = seed_data["pharmacy_2"]
    med_1 = seed_data["med_1"]
    batch_1 = seed_data["batch_1"]

    # 1. Expired batch cannot be listed
    expired_resp = client.post(
        "/surplus",
        headers=headers_1,
        json={
            "medicine_id": med_1.id,
            "batch_id": batch_1.id,
            "available_quantity": 5,
            "expiry_date": (date.today() - timedelta(days=1)).isoformat(),
        },
    )
    assert expired_resp.status_code == 400

    # 2. Double-listing same batch cannot exceed StockBatch.quantity (50)
    first = client.post(
        "/surplus",
        headers=headers_1,
        json={"medicine_id": med_1.id, "batch_id": batch_1.id, "available_quantity": 35},
    )
    assert first.status_code == 201
    listing_id = first.json()["id"]

    second = client.post(
        "/surplus",
        headers=headers_1,
        json={"medicine_id": med_1.id, "batch_id": batch_1.id, "available_quantity": 20},
    )
    assert second.status_code == 400

    # 3. Nearby pharmacy with open shortage alert ranks in /surplus/{id}/matches
    db_session.add(
        Alert(
            pharmacy_id=pharmacy_2.id,
            medicine_id=med_1.id,
            alert_type="shortage",
            risk_level="high",
            status="open",
            reason="Covers 1.0 days",
        )
    )
    db_session.commit()

    matches = client.get(f"/surplus/{listing_id}/matches", headers=headers_1)
    assert matches.status_code == 200
    assert len(matches.json()) == 1
    assert matches.json()[0]["pharmacy_id"] == pharmacy_2.id
    assert matches.json()[0]["shortage_risk"] == "high"

    # Nearby list computes match_score boosted by shortage urgency
    nearby = client.get("/surplus/nearby", headers=headers_2)
    assert nearby.status_code == 200
    assert nearby.json()["items"][0]["match_score"] > 1.0

    # 4. Requester can cancel outgoing request, and owner can decline a new request
    req1 = client.post(
        f"/surplus/{listing_id}/request", headers=headers_2, json={"requested_quantity": 10}
    ).json()["id"]
    can_res = client.patch(
        f"/surplus/requests/{req1}", headers=headers_2, json={"status": "cancelled"}
    )
    assert can_res.status_code == 200
    assert can_res.json()["status"] == "cancelled"

    req2 = client.post(
        f"/surplus/{listing_id}/request", headers=headers_2, json={"requested_quantity": 10}
    ).json()["id"]
    dec_res = client.patch(
        f"/surplus/requests/{req2}", headers=headers_1, json={"status": "declined"}
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == "declined"
