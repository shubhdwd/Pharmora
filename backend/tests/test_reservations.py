from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.base import utcnow
from app.services.inventory_service import get_pharmacy_free_stock
from app.services.reservation_service import expire_stale_reservations


def test_reservation_stock_validation_and_confirm_hold(
    client: TestClient, seed_data: dict, db_session: Session
) -> None:
    pharmacy_1 = seed_data["pharmacy_1"]
    headers_1 = seed_data["headers_1"]
    headers_2 = seed_data["headers_2"]
    med_1 = seed_data["med_1"]
    batch_1 = seed_data["batch_1"]  # quantity=50

    over = client.post(
        "/reservations",
        json={
            "pharmacy_id": pharmacy_1.id,
            "medicine_id": med_1.id,
            "anonymous_patient_id": "anon-patient-1",
            "quantity": 60,
        },
    )
    assert over.status_code == 409

    res1 = client.post(
        "/reservations",
        json={
            "pharmacy_id": pharmacy_1.id,
            "medicine_id": med_1.id,
            "anonymous_patient_id": "anon-patient-1",
            "quantity": 30,
        },
    )
    assert res1.status_code == 201, res1.text
    res1_id = res1.json()["id"]
    assert res1.json()["status"] == "pending"

    pat_view = client.get(
        f"/reservations/{res1_id}?anonymous_patient_id=anon-patient-1"
    )
    assert pat_view.status_code == 200
    assert pat_view.json()["id"] == res1_id

    assert client.get(f"/reservations/{res1_id}", headers=headers_2).status_code == 404
    assert client.patch(f"/reservations/{res1_id}/confirm", headers=headers_2).status_code == 404

    conf = client.patch(
        f"/reservations/{res1_id}/confirm",
        headers=headers_1,
        json={"hold_hours": 12},
    )
    assert conf.status_code == 200
    assert conf.json()["status"] == "confirmed"
    assert conf.json()["expires_at"] is not None

    # Dev 1 stock_batches.quantity is untouched, while free stock reflects the 30-unit hold
    db_session.refresh(batch_1)
    assert batch_1.quantity == 50
    assert get_pharmacy_free_stock(db_session, pharmacy_id=pharmacy_1.id, medicine_id=med_1.id) == 20

    res2_over = client.post(
        "/reservations",
        json={
            "pharmacy_id": pharmacy_1.id,
            "medicine_id": med_1.id,
            "anonymous_patient_id": "anon-patient-2",
            "quantity": 25,
        },
    )
    assert res2_over.status_code == 409


def test_reservation_expiration_releases_hold(
    client: TestClient, seed_data: dict, db_session: Session
) -> None:
    pharmacy_1 = seed_data["pharmacy_1"]
    headers_1 = seed_data["headers_1"]
    med_1 = seed_data["med_1"]

    res = client.post(
        "/reservations",
        json={
            "pharmacy_id": pharmacy_1.id,
            "medicine_id": med_1.id,
            "anonymous_patient_id": "anon-patient-exp",
            "quantity": 20,
        },
    ).json()
    res_id = res["id"]

    client.patch(
        f"/reservations/{res_id}/confirm",
        headers=headers_1,
        json={"hold_hours": 1},
    )
    assert get_pharmacy_free_stock(db_session, pharmacy_id=pharmacy_1.id, medicine_id=med_1.id) == 30

    future_time = utcnow() + timedelta(hours=2)
    expired_count = expire_stale_reservations(db_session, now=future_time)
    assert expired_count == 1
    assert expire_stale_reservations(db_session, now=future_time) == 0

    assert get_pharmacy_free_stock(db_session, pharmacy_id=pharmacy_1.id, medicine_id=med_1.id) == 50

    view = client.get(f"/reservations/{res_id}?anonymous_patient_id=anon-patient-exp")
    assert view.status_code == 200
    assert view.json()["status"] == "expired"
