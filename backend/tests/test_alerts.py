from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import AuditLog


def test_create_and_list_alerts_with_filters(client: TestClient, seed_data: dict) -> None:
    headers_1 = seed_data["headers_1"]
    med_1 = seed_data["med_1"]
    med_2 = seed_data["med_2"]

    resp1 = client.post(
        "/alerts",
        headers=headers_1,
        json={
            "medicine_id": med_1.id,
            "stock_batch_id": seed_data["batch_1"].id,
            "alert_type": "shortage",
            "risk_level": "high",
            "reason": "Stock below reorder threshold",
        },
    )
    assert resp1.status_code == 201, resp1.text
    alert_1 = resp1.json()
    assert alert_1["status"] == "open"
    assert alert_1["risk_level"] == "high"

    resp2 = client.post(
        "/alerts",
        headers=headers_1,
        json={
            "medicine_id": med_2.id,
            "alert_type": "expiry",
            "risk_level": "critical",
            "reason": "Batch expires in 15 days",
        },
    )
    assert resp2.status_code == 201

    list_resp = client.get(
        "/alerts?alert_type=shortage&risk_level=high&status=open",
        headers=headers_1,
    )
    assert list_resp.status_code == 200
    body = list_resp.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == alert_1["id"]


def test_duplicate_open_alert_prevented(client: TestClient, seed_data: dict) -> None:
    headers_1 = seed_data["headers_1"]
    med_1 = seed_data["med_1"]

    payload = {
        "medicine_id": med_1.id,
        "alert_type": "shortage",
        "risk_level": "medium",
        "reason": "Low stock",
    }
    first = client.post("/alerts", headers=headers_1, json=payload)
    assert first.status_code == 201

    dup = client.post("/alerts", headers=headers_1, json=payload)
    assert dup.status_code == 409

    expiry = client.post(
        "/alerts",
        headers=headers_1,
        json={
            "medicine_id": med_1.id,
            "alert_type": "expiry",
            "risk_level": "low",
            "reason": "Expiring soon",
        },
    )
    assert expiry.status_code == 201


def test_alert_lifecycle_and_audit_trail(
    client: TestClient, seed_data: dict, db_session: Session
) -> None:
    headers_1 = seed_data["headers_1"]
    med_1 = seed_data["med_1"]

    created = client.post(
        "/alerts",
        headers=headers_1,
        json={
            "medicine_id": med_1.id,
            "alert_type": "shortage",
            "risk_level": "high",
            "reason": "Initial shortage",
        },
    ).json()
    alert_id = created["id"]

    ack = client.patch(
        f"/alerts/{alert_id}/acknowledge",
        headers=headers_1,
        json={"reason": "Ordered from supplier"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"
    assert ack.json()["acknowledged_at"] is not None

    resolved = client.patch(
        f"/alerts/{alert_id}/resolve",
        headers=headers_1,
        json={"reason": "Replenished"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolved_at"] is not None

    dismissed = client.patch(f"/alerts/{alert_id}/dismiss", headers=headers_1)
    assert dismissed.status_code == 409

    recreated = client.post(
        "/alerts",
        headers=headers_1,
        json={
            "medicine_id": med_1.id,
            "alert_type": "shortage",
            "risk_level": "medium",
            "reason": "New shortage",
        },
    )
    assert recreated.status_code == 201

    logs = db_session.scalars(
        select(AuditLog).where(AuditLog.entity_type == "alert", AuditLog.entity_id == alert_id)
    ).all()
    actions = {log.action for log in logs}
    assert {"alert.created", "alert.acknowledged", "alert.resolved"}.issubset(actions)


def test_alert_pharmacy_isolation_and_invalid_ids(
    client: TestClient, seed_data: dict
) -> None:
    headers_1 = seed_data["headers_1"]
    headers_2 = seed_data["headers_2"]
    med_1 = seed_data["med_1"]

    created = client.post(
        "/alerts",
        headers=headers_1,
        json={
            "medicine_id": med_1.id,
            "alert_type": "shortage",
            "risk_level": "high",
            "reason": "Private alert",
        },
    ).json()

    assert client.get(f"/alerts/{created['id']}", headers=headers_2).status_code == 404
    assert client.patch(f"/alerts/{created['id']}/acknowledge", headers=headers_2).status_code == 404
    assert client.get("/alerts", headers=headers_2).json()["total"] == 0

    bad_med = client.post(
        "/alerts",
        headers=headers_1,
        json={
            "medicine_id": "nonexistent-med-uuid",
            "alert_type": "shortage",
            "risk_level": "low",
            "reason": "Unknown medicine",
        },
    )
    assert bad_med.status_code == 404

    assert client.get("/alerts").status_code == 401
