from datetime import date, datetime, timedelta
import logging
from typing import Callable, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.alert import Alert
from app.models.base import Pharmacy, StockBatch, utcnow
from app.models.notification import Notification
from app.models.reservation import Reservation
from app.models.surplus import SurplusListing
from app.services.alert_service import reconcile_pharmacy_alerts
from app.services.audit_service import record_audit_log
from app.services.inventory_service import get_pharmacy_free_stock
from app.services.notification_service import process_pending_notification_triggers
from app.services.reservation_service import expire_stale_reservations

logger = logging.getLogger("medisyn.scheduler")

_scheduler: Optional[BackgroundScheduler] = None

DEFAULT_SHORTAGE_CLEAR_THRESHOLD = 10


def refresh_basic_stock_statuses(db: Session, *, today: Optional[date] = None) -> int:
    """Non-destructively count expired non-quarantined batches (without mutating Dev 1 rows)."""
    ref_date = today or date.today()
    expired_count = db.scalar(
        select(func.count())
        .select_from(StockBatch)
        .where(
            StockBatch.is_quarantined.is_(False),
            StockBatch.expiry_date.is_not(None),
            StockBatch.expiry_date < ref_date,
        )
    )
    return int(expired_count or 0)


def run_hourly_job(session_factory: Callable[[], Session] = SessionLocal) -> dict[str, int]:
    """Hourly job: expire reservation holds, trigger back-in-stock notifications, inspect stock."""
    db = session_factory()
    try:
        expired_reservations = expire_stale_reservations(db)
        notifications_sent = process_pending_notification_triggers(db)
        expired_batches_detected = refresh_basic_stock_statuses(db)
        result = {
            "expired_reservations": expired_reservations,
            "notifications_sent": notifications_sent,
            "expired_batches_detected": expired_batches_detected,
        }
        logger.info("Hourly job completed: %s", result)
        return result
    except Exception:
        db.rollback()
        logger.exception("Hourly job failed.")
        raise
    finally:
        db.close()


def resolve_cleared_alerts(
    db: Session,
    *,
    today: Optional[date] = None,
    shortage_clear_threshold: int = DEFAULT_SHORTAGE_CLEAR_THRESHOLD,
) -> int:
    """Nightly helper: resolve open/acknowledged alerts whose underlying conditions cleared."""
    ref_date = today or date.today()
    active_alerts = list(
        db.scalars(
            select(Alert).where(Alert.status.in_(["open", "acknowledged"]))
        ).all()
    )
    resolved_count = 0
    now = utcnow()

    for alert in active_alerts:
        should_resolve = False
        if alert.alert_type == "shortage":
            free_qty = get_pharmacy_free_stock(
                db, pharmacy_id=alert.pharmacy_id, medicine_id=alert.medicine_id
            )
            if free_qty > shortage_clear_threshold:
                should_resolve = True
        elif alert.alert_type == "expiry" and alert.stock_batch_id is not None:
            batch = db.get(StockBatch, alert.stock_batch_id)
            if (
                batch is None
                or batch.quantity <= 0
                or batch.is_quarantined
                or (batch.expiry_date is not None and batch.expiry_date < ref_date)
            ):
                should_resolve = True

        if should_resolve:
            alert.status = "resolved"
            alert.resolved_at = now
            alert.reason = f"{alert.reason} | auto-resolved: underlying condition cleared"
            record_audit_log(
                db,
                pharmacy_id=alert.pharmacy_id,
                actor_type="SYSTEM",
                actor_id="scheduler",
                action="alert.auto_resolved",
                entity_type="alert",
                entity_id=alert.id,
                details={"alert_type": alert.alert_type},
            )
            resolved_count += 1

    if resolved_count > 0:
        db.commit()
    return resolved_count


def run_nightly_job(session_factory: Callable[[], Session] = SessionLocal) -> dict[str, int]:
    """Nightly job: auto-resolve cleared alerts and record basic operational summary."""
    db = session_factory()
    try:
        resolved_alerts = resolve_cleared_alerts(db)
        created_alerts = 0
        active_pids = list(
            db.scalars(select(Pharmacy.id).where(Pharmacy.is_active.is_(True))).all()
        )
        for pid in active_pids:
            stats = reconcile_pharmacy_alerts(db, pharmacy_id=pid)
            created_alerts += stats["created"]
            resolved_alerts += stats["resolved"]
        open_alerts = db.scalar(
            select(func.count()).select_from(Alert).where(Alert.status == "open")
        ) or 0
        confirmed_holds = db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(Reservation.status == "confirmed")
        ) or 0
        result = {
            "created_alerts": created_alerts,
            "resolved_alerts": resolved_alerts,
            "open_alerts": int(open_alerts),
            "confirmed_holds": int(confirmed_holds),
        }
        record_audit_log(
            db,
            actor_type="SYSTEM",
            actor_id="scheduler",
            action="scheduler.nightly_summary",
            entity_type="system",
            entity_id="nightly",
            details=result,
        )
        db.commit()
        logger.info("Nightly job completed: %s", result)
        return result
    except Exception:
        db.rollback()
        logger.exception("Nightly job failed.")
        raise
    finally:
        db.close()


def cleanup_expired_records(db: Session, *, now: Optional[datetime] = None) -> dict[str, int]:
    """Weekly helper: mark expired surplus listings and prune old read notifications (>90d)."""
    ref_now = now or utcnow()
    ref_date = ref_now.date()

    expired_listings = list(
        db.scalars(
            select(SurplusListing).where(
                SurplusListing.status.in_(["available", "partially_claimed"]),
                SurplusListing.expiry_date < ref_date,
            )
        ).all()
    )
    for listing in expired_listings:
        listing.status = "expired"

    cutoff = ref_now - timedelta(days=90)
    deleted_res = db.execute(
        delete(Notification).where(
            Notification.status == "read",
            Notification.read_at.is_not(None),
            Notification.read_at < cutoff,
        )
    )
    pruned_notifications = int(deleted_res.rowcount or 0)

    if expired_listings or pruned_notifications:
        db.commit()

    return {
        "expired_surplus_listings": len(expired_listings),
        "pruned_read_notifications": pruned_notifications,
    }


def run_weekly_job(session_factory: Callable[[], Session] = SessionLocal) -> dict[str, int]:
    """Weekly job: clean up expired records and generate operational report."""
    db = session_factory()
    try:
        cleanup_stats = cleanup_expired_records(db)
        total_surplus_active = db.scalar(
            select(func.count())
            .select_from(SurplusListing)
            .where(SurplusListing.status.in_(["available", "partially_claimed"]))
        ) or 0
        report = {
            **cleanup_stats,
            "active_surplus_listings": int(total_surplus_active),
        }
        record_audit_log(
            db,
            actor_type="SYSTEM",
            actor_id="scheduler",
            action="scheduler.weekly_report",
            entity_type="system",
            entity_id="weekly",
            details=report,
        )
        db.commit()
        logger.info("Weekly job completed: %s", report)
        return report
    except Exception:
        db.rollback()
        logger.exception("Weekly job failed.")
        raise
    finally:
        db.close()


def create_scheduler() -> BackgroundScheduler:
    """Create and configure the APScheduler instance with idempotent job settings."""
    settings = get_settings()
    scheduler = BackgroundScheduler(timezone=settings.scheduler_timezone)

    scheduler.add_job(
        run_hourly_job,
        trigger="interval",
        hours=1,
        id="medisyn_hourly_job",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        run_nightly_job,
        trigger="cron",
        hour=2,
        minute=0,
        id="medisyn_nightly_job",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        run_weekly_job,
        trigger="cron",
        day_of_week="sun",
        hour=3,
        minute=0,
        id="medisyn_weekly_job",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    return scheduler


def start_scheduler() -> Optional[BackgroundScheduler]:
    """Start the background scheduler if enabled and not already running."""
    global _scheduler
    settings = get_settings()
    if not settings.scheduler_enabled:
        logger.info("Scheduler disabled via SCHEDULER_ENABLED=false.")
        return None
    if _scheduler is not None and _scheduler.running:
        return _scheduler

    _scheduler = create_scheduler()
    _scheduler.start()
    logger.info("APScheduler started with %d jobs.", len(_scheduler.get_jobs()))
    return _scheduler


def shutdown_scheduler() -> None:
    """Gracefully shut down the background scheduler."""
    global _scheduler
    if _scheduler is not None:
        if _scheduler.running:
            _scheduler.shutdown(wait=False)
            logger.info("APScheduler shut down.")
        _scheduler = None
