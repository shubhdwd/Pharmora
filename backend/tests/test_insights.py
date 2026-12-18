from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.base import SearchEvent


def test_unmet_demand_privacy_threshold_and_aggregation(
    client: TestClient, seed_data: dict, db_session: Session
) -> None:
    pharmacy_1 = seed_data["pharmacy_1"]
    headers_1 = seed_data["headers_1"]
    med_1 = seed_data["med_1"]
    med_2 = seed_data["med_2"]

    for i in range(2):
        db_session.add(
            SearchEvent(
                anon_id=f"sess-m1-{i}",
                medicine_id=med_1.id,
                medicine_query="Amoxicillin",
                area_cell=pharmacy_1.area_cell,
                radius_km=5.0,
                found=False,
            )
        )

    for i in range(4):
        db_session.add(
            SearchEvent(
                anon_id=f"sess-m2-{i}",
                medicine_id=med_2.id,
                medicine_query="Paracetamol",
                area_cell=pharmacy_1.area_cell,
                radius_km=5.0,
                found=False,
            )
        )
    db_session.add(
        SearchEvent(
            anon_id="sess-m2-ok",
            medicine_id=med_2.id,
            medicine_query="Paracetamol",
            area_cell=pharmacy_1.area_cell,
            radius_km=5.0,
            found=True,
        )
    )
    db_session.commit()

    resp = client.get("/insights/unmet-demand", headers=headers_1)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["medicine_id"] == med_2.id
    assert body["items"][0]["unsuccessful_searches"] == 4
    assert body["items"][0]["total_searches"] == 5
    assert "anon_id" not in resp.text

    med1_detail = client.get(f"/insights/unmet-demand/{med_1.id}", headers=headers_1)
    assert med1_detail.status_code == 200
    assert med1_detail.json()["total_searches"] == 0
    assert med1_detail.json()["area_breakdown"] == []

    med2_detail = client.get(f"/insights/unmet-demand/{med_2.id}", headers=headers_1)
    assert med2_detail.status_code == 200
    detail_json = med2_detail.json()
    assert detail_json["total_unsuccessful_searches"] == 4
    assert detail_json["total_searches"] == 5
    assert len(detail_json["area_breakdown"]) == 1
    assert len(detail_json["daily_trend"]) == 1

    summary = client.get("/insights/summary", headers=headers_1)
    assert summary.status_code == 200
    assert summary.json()["qualifying_medicines_count"] == 1
    assert summary.json()["total_unsuccessful_searches"] == 4
