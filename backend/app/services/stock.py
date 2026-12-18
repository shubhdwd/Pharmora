from datetime import date, datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.config import settings
from app.models.entities import Feedback, Pharmacy, SalesDaily, StockBatch
from app.services.inventory_service import get_active_reserved_quantity


def _utcnow():
    return datetime.now(timezone.utc)


def get_last_stock(pharmacy_id: str, medicine_id: str, db: Session) -> dict:
    today = date.today()
    batches = (
        db.query(StockBatch)
        .filter(
            StockBatch.pharmacy_id == pharmacy_id,
            StockBatch.medicine_id == medicine_id,
            StockBatch.is_quarantined == False,  # noqa: E712
        )
        .all()
    )
    valid = [b for b in batches if b.expiry_date is None or b.expiry_date >= today]
    physical_qty = sum(b.quantity for b in valid)
    reserved_qty = get_active_reserved_quantity(
        db, pharmacy_id=pharmacy_id, medicine_id=medicine_id
    )
    total_qty = max(0, physical_qty - reserved_qty)
    last_as_of = max((b.as_of for b in valid), default=None)
    return {
        "total_qty": total_qty,
        "physical_qty": physical_qty,
        "reserved_qty": reserved_qty,
        "last_as_of": last_as_of,
        "batches": valid,
    }


def avg_daily_sales(pharmacy_id: str, medicine_id: str, db: Session, days: int = 7) -> float:
    since = date.today() - timedelta(days=days)
    rows = (
        db.query(SalesDaily)
        .filter(
            SalesDaily.pharmacy_id == pharmacy_id,
            SalesDaily.medicine_id == medicine_id,
            SalesDaily.sale_date >= since,
        )
        .all()
    )
    if not rows:
        return 0.0
    valid = [r for r in rows if r.open_flag]
    if not valid:
        return 0.0
    return sum(r.units_sold for r in valid) / max(len(valid), 1)


def estimate_stock(pharmacy_id: str, medicine_id: str, db: Session) -> dict:
    stock = get_last_stock(pharmacy_id, medicine_id, db)
    last_qty = stock["total_qty"]
    last_as_of = stock["last_as_of"]
    avg = avg_daily_sales(pharmacy_id, medicine_id, db, days=7)
    if last_as_of is None:
        est = 0.0
        days_since = None
    else:
        as_of = last_as_of
        if as_of.tzinfo is None:
            as_of = as_of.replace(tzinfo=timezone.utc)
        days_since = max((_utcnow() - as_of).total_seconds() / 86400.0, 0.0)
        est = max(last_qty - (avg * days_since), 0.0)

    if last_qty <= 0 and est <= 0:
        status = "OUT_OF_STOCK"
    elif est <= 0:
        status = "OUT_OF_STOCK"
    elif est < settings.low_stock_days_threshold * max(avg, 0.0) or (avg == 0 and est <= 1):
        status = (
            "LOW_STOCK"
            if est < max(settings.low_stock_days_threshold * max(avg, 1), 1)
            else "IN_STOCK"
        )
    else:
        status = "IN_STOCK"

    if avg > 0 and est > 0:
        days_cover = est / avg
        if days_cover <= 0:
            status = "OUT_OF_STOCK"
        elif days_cover < settings.low_stock_days_threshold:
            status = "LOW_STOCK"
        else:
            status = "IN_STOCK"
    elif avg == 0 and est > 0:
        status = "LOW_STOCK" if est <= 1 else "IN_STOCK"

    explanation = (
        f"Last reported {last_qty} (held={stock['reserved_qty']}), "
        f"avg daily sales {avg:.2f}, {0.0 if days_since is None else round(days_since,2)} days since sync; "
        f"est_qty={est:.2f}"
    )
    return {
        "total_qty": last_qty,
        "physical_qty": stock["physical_qty"],
        "reserved_qty": stock["reserved_qty"],
        "est_quantity": round(est, 2),
        "avg_daily_sales_7d": round(avg, 3),
        "last_as_of": last_as_of,
        "days_since_sync": None if days_since is None else round(days_since, 3),
        "status": status,
        "explanation": explanation,
        "batches": stock["batches"],
    }


def confidence_for(
    pharmacy: Pharmacy,
    medicine_id: str,
    db: Session,
    base_status: str | None = None,
) -> dict:
    now = _utcnow()
    last_sync = pharmacy.last_sync_at
    tau = (
        settings.confidence_tau_hours_manual
        if (pharmacy.sync_mode or "MANUAL").upper() == "MANUAL"
        else settings.confidence_tau_hours_connector
    )
    if last_sync is None:
        conf = 0.2
        age_hours = None
    else:
        ls = last_sync if last_sync.tzinfo else last_sync.replace(tzinfo=timezone.utc)
        age_hours = max((now - ls).total_seconds() / 3600.0, 0.0)
        conf = pow(2.718281828, -(age_hours / max(tau, 1.0)))

    explanation_parts = [f"tau={tau}h"]
    if age_hours is not None:
        explanation_parts.append(f"age_hours={age_hours:.2f}")

    # Quorum-based feedback adjustment (deduplicated per anon_id)
    window = now - timedelta(hours=settings.confidence_feedback_window_hours)
    recent = (
        db.query(Feedback)
        .filter(
            Feedback.pharmacy_id == pharmacy.id,
            Feedback.medicine_id == medicine_id,
            Feedback.reported_at >= window,
        )
        .order_by(Feedback.reported_at.desc())
        .all()
    )
    if recent:
        latest_by_anon: dict[str, Feedback] = {}
        for fb in recent:
            if fb.anon_id not in latest_by_anon:
                latest_by_anon[fb.anon_id] = fb

        neg_votes = sum(1 for fb in latest_by_anon.values() if fb.available is False)
        pos_votes = sum(1 for fb in latest_by_anon.values() if fb.available is True)
        latest = recent[0]

        if latest.available is False:
            if neg_votes >= 2:
                conf = conf * settings.confidence_feedback_not_available_multiplier
                explanation_parts.append(f"quorum_not_available_{neg_votes}_x0.4")
            else:
                conf = conf * 0.75
                explanation_parts.append("single_not_available_feedback_x0.75")
        else:
            if pos_votes >= 2:
                conf = max(conf, settings.confidence_feedback_available_floor)
                explanation_parts.append(f"quorum_available_{pos_votes}_floor_0.9")
            else:
                conf = max(conf, min(0.75, conf + 0.15))
                explanation_parts.append("single_available_feedback_boost")

    conf = max(0.0, min(conf, 1.0))
    if conf >= 0.75:
        label = "HIGH"
    elif conf >= 0.4:
        label = "MEDIUM"
    else:
        label = "LOW"
    return {
        "confidence": round(conf, 4),
        "confidence_label": label,
        "last_sync_at": last_sync,
        "explanation": "; ".join(explanation_parts),
    }
