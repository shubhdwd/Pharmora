from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import AuditLog
from app.services.reorder_calculator import calculate_reorder_plan


def test_reorder_calculation_and_moq_pack_rounding() -> None:
    plan = calculate_reorder_plan(
        available_stock=12,
        pending_orders=5,
        daily_demand_estimate=5.0,
        lead_time_days=4,
        review_period_days=6,
        safety_stock=10,
        moq=30,
        pack_size=10,
    )
    assert plan.reorder_point == 30
    assert plan.order_up_to_level == 60
    assert plan.raw_suggested_quantity == 43
    assert plan.suggested_quantity == 50

    plan_moq = calculate_reorder_plan(
        available_stock=50,
        pending_orders=0,
        daily_demand_estimate=5.0,
        lead_time_days=4,
        review_period_days=6,
        safety_stock=10,
        moq=25,
        pack_size=10,
    )
    assert plan_moq.raw_suggested_quantity == 10
    assert plan_moq.suggested_quantity == 30

    plan_zero = calculate_reorder_plan(
        available_stock=40,
        pending_orders=25,
        daily_demand_estimate=5.0,
        lead_time_days=4,
        review_period_days=6,
        safety_stock=10,
        moq=30,
        pack_size=10,
    )
    assert plan_zero.suggested_quantity == 0


def test_reorder_api_generate_accept_reject_and_isolation(
    client: TestClient, seed_data: dict, db_session: Session
) -> None:
    headers_1 = seed_data["headers_1"]
    headers_2 = seed_data["headers_2"]
    med_1 = seed_data["med_1"]  # pack_size=10, batch_1 has quantity=50, supplier moq=30, lead=4

    resp = client.post(
        "/reorder/generate",
        headers=headers_1,
        json={
            "medicine_id": med_1.id,
            "review_period_days": 7,
            "daily_demand_estimate": 10.0,
            "safety_stock": 15,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    # order_up_to = 10*(4+7)+15 = 125; available=50, pending=0 -> raw=75 -> pack_size 10 => 80
    assert data["reorder_point"] == 55
    assert data["order_up_to_level"] == 125
    assert data["suggested_quantity"] == 80
    assert data["status"] == "pending"
    assert "ReorderPoint=55" in data["explanation"]

    suggestion_id = data["id"]

    assert client.get(f"/reorder/{suggestion_id}", headers=headers_2).status_code == 404
    assert client.patch(f"/reorder/{suggestion_id}/accept", headers=headers_2).status_code == 404

    accept_resp = client.patch(
        f"/reorder/{suggestion_id}/accept",
        headers=headers_1,
        json={"note": "Approved for weekly PO"},
    )
    assert accept_resp.status_code == 200
    assert accept_resp.json()["status"] == "accepted"

    reject_resp = client.patch(f"/reorder/{suggestion_id}/reject", headers=headers_1)
    assert reject_resp.status_code == 409

    logs = db_session.scalars(
        select(AuditLog).where(
            AuditLog.entity_type == "reorder_suggestion",
            AuditLog.entity_id == suggestion_id,
        )
    ).all()
    assert {"reorder.generated", "reorder.accepted"}.issubset({l.action for l in logs})
