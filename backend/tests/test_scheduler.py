from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.base import utcnow
from app.models.reservation import Reservation
from app.models.surplus import SurplusListing
from app.services.scheduler_service import (
    cleanup_expired_records,
    create_scheduler,
    refresh_basic_stock_statuses,
    resolve_cleared_alerts,
    run_hourly_job,
    run_nightly_job,
    run_weekly_job,
)


def test_scheduler_jobs_configuration() -> None:
    scheduler = create_scheduler()
    job_ids = {job.id for job in scheduler.get_jobs()}
    assert job_ids == {
        "medisyn_hourly_job",
        "medisyn_nightly_job",
        "medisyn_weekly_job",
    }
    for job in scheduler.get_jobs():
        assert job.max_instances == 1
        assert job.coalesce is True


def test_scheduler_hourly_nightly_weekly_idempotency(
    db_session: Session, seed_data: dict
) -> None:
    pharmacy_1 = seed_data["pharmacy_1"]
    med_1 = seed_data["med_1"]
    batch_1 = seed_data["batch_1"]  # quantity=50

    res = Reservation(
        pharmacy_id=pharmacy_1.id,
        medicine_id=med_1.id,
        anonymous_patient_id="sched-pat-1",
        quantity=10,
        status="confirmed",
        expires_at=utcnow() - timedelta(hours=1),
    )
    db_session.add(res)

    alert = Alert(
        pharmacy_id=pharmacy_1.id,
        medicine_id=med_1.id,
        stock_batch_id=batch_1.id,
        alert_type="shortage",
        risk_level="high",
        status="open",
        reason="Earlier shortage",
    )
    db_session.add(alert)

    listing = SurplusListing(
        pharmacy_id=pharmacy_1.id,
        medicine_id=med_1.id,
        batch_id=batch_1.id,
        available_quantity=5,
        expiry_date=date.today() - timedelta(days=1),
        status="available",
    )
    db_session.add(listing)
    db_session.commit()

    class _SessionProxy:
        def __init__(self, s: Session) -> None:
            self._s = s

        def __getattr__(self, name: str):
            return getattr(self._s, name)

        def close(self) -> None:
            pass

    factory = lambda: _SessionProxy(db_session)  # noqa: E731

    first_hourly = run_hourly_job(session_factory=factory)
    assert first_hourly["expired_reservations"] == 1
    second_hourly = run_hourly_job(session_factory=factory)
    assert second_hourly["expired_reservations"] == 0
    assert second_hourly["notifications_sent"] == 0

    first_nightly = run_nightly_job(session_factory=factory)
    assert first_nightly["resolved_alerts"] == 1
    second_nightly = run_nightly_job(session_factory=factory)
    assert second_nightly["resolved_alerts"] == 0

    first_weekly = run_weekly_job(session_factory=factory)
    assert first_weekly["expired_surplus_listings"] == 1
    second_weekly = run_weekly_job(session_factory=factory)
    assert second_weekly["expired_surplus_listings"] == 0

    assert refresh_basic_stock_statuses(db_session) == 0
    assert resolve_cleared_alerts(db_session) == 0
    assert cleanup_expired_records(db_session)["expired_surplus_listings"] == 0
