from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.base import StockBatch
from app.services.notification_service import process_pending_notification_triggers


def test_back_in_stock_subscribe_trigger_dedupe_read_unsubscribe(
    client: TestClient, seed_data: dict, db_session: Session
) -> None:
    med_2 = seed_data["med_2"]
    pharmacy_1 = seed_data["pharmacy_1"]

    sub_resp = client.post(
        "/notify",
        json={
            "anonymous_user_id": "anon-user-99",
            "medicine_id": med_2.id,
            "area_code": pharmacy_1.area_cell,
        },
    )
    assert sub_resp.status_code == 201, sub_resp.text
    sub_id = sub_resp.json()["id"]

    dup_resp = client.post(
        "/notify",
        json={
            "anonymous_user_id": "anon-user-99",
            "medicine_id": med_2.id,
            "area_code": pharmacy_1.area_cell,
        },
    )
    assert dup_resp.status_code == 409

    assert process_pending_notification_triggers(db_session) == 0

    db_session.add(
        StockBatch(
            pharmacy_id=pharmacy_1.id,
            medicine_id=med_2.id,
            batch_no="BATCH-M2",
            quantity=25,
            expiry_date=date.today() + timedelta(days=90),
            is_quarantined=False,
        )
    )
    db_session.commit()

    assert process_pending_notification_triggers(db_session) == 1
    assert process_pending_notification_triggers(db_session) == 0

    list_resp = client.get("/notifications?anonymous_user_id=anon-user-99")
    assert list_resp.status_code == 200
    body = list_resp.json()
    assert body["total"] == 1
    notif = body["items"][0]
    assert notif["status"] == "unread"
    assert notif["channel"] == "in_app"

    read_resp = client.patch(
        f"/notifications/{notif['id']}/read?anonymous_user_id=anon-user-99"
    )
    assert read_resp.status_code == 200
    assert read_resp.json()["status"] == "read"
    assert read_resp.json()["read_at"] is not None

    del_resp = client.delete(f"/notify/{sub_id}?anonymous_user_id=anon-user-99")
    assert del_resp.status_code == 204
