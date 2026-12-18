from datetime import datetime, timezone
import hashlib
from typing import Optional

from fastapi import APIRouter, Body, Depends, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.config import settings
from app.core.auth import security_scheme
from app.database import get_db
from app.dependencies import get_connector_pharmacy, get_current_user, require_pharmacy_access
from app.models.entities import (
    IngestLog,
    MedicineMatchReview,
    Pharmacy,
    PharmacyApiKey,
    PharmacyUser,
    SalesDaily,
    StockBatch,
    User,
)
from app.schemas.ingest import IngestBatchRequest, IngestBatchResponse, IngestRowError
from app.services.alert_service import reconcile_pharmacy_alerts
from app.services.audit import log_audit
from app.services.csv_adapter import parse_inventory_csv
from app.services.ledger_service import record_stock_transaction
from app.services.matching import match_medicine
from app.services.notification_service import trigger_notifications_for_medicine
from app.utils.normalize import normalize_text
from app.utils.security import decode_token, hash_api_key

router = APIRouter(prefix="/ingest", tags=["ingest"])


def _process_ingest_batch(
    db: Session,
    *,
    pharmacy_id: str,
    payload: IngestBatchRequest,
    actor_type: str,
    actor_id: str,
) -> IngestBatchResponse:
    existing = db.query(IngestLog).filter_by(pharmacy_id=pharmacy_id, file_hash=payload.file_hash).first()
    if existing:
        return IngestBatchResponse(
            ingest_id=existing.id,
            status="DUPLICATE",
            total_rows=existing.total_rows,
            accepted_rows=existing.accepted_rows,
            rejected_rows=existing.rejected_rows,
            unmatched_rows=existing.unmatched_rows,
            review_rows=existing.review_rows,
            duplicate=True,
            existing_ingest_id=existing.id,
            errors=existing.errors or [],
        )

    log = IngestLog(
        pharmacy_id=pharmacy_id,
        file_hash=payload.file_hash,
        source_file=payload.source_file,
        status="PROCESSED",
        total_rows=len(payload.rows),
    )
    db.add(log)
    db.flush()

    errors: list[IngestRowError] = []
    accepted = rejected = unmatched = review = 0
    restocked_medicine_ids: set[str] = set()

    for row in payload.rows:
        try:
            mr = match_medicine(
                db, row.medicine_name, salt=row.salt, strength=row.strength, form=row.form
            )
            if mr.status == "NEEDS_REVIEW":
                review += 1
                db.add(
                    MedicineMatchReview(
                        pharmacy_id=pharmacy_id,
                        ingest_log_id=log.id,
                        raw_name=row.medicine_name,
                        normalized_name=normalize_text(row.medicine_name),
                        strength=row.strength,
                        dosage_form=row.form,
                        candidates=mr.candidates,
                        status="NEEDS_REVIEW",
                    )
                )
                errors.append(
                    IngestRowError(
                        row_id=row.row_id,
                        code="NEEDS_REVIEW",
                        message=f"Uncertain match (score={mr.score:.1f}); queued for review",
                    )
                )
                continue
            if mr.status != "AUTO_MATCHED" or not mr.medicine:
                unmatched += 1
                db.add(
                    MedicineMatchReview(
                        pharmacy_id=pharmacy_id,
                        ingest_log_id=log.id,
                        raw_name=row.medicine_name,
                        normalized_name=normalize_text(row.medicine_name),
                        strength=row.strength,
                        dosage_form=row.form,
                        candidates=mr.candidates,
                        status="UNMATCHED",
                    )
                )
                errors.append(
                    IngestRowError(
                        row_id=row.row_id,
                        code="UNMATCHED",
                        message="Medicine could not be matched safely",
                    )
                )
                continue

            med = mr.medicine
            batch = (
                db.query(StockBatch)
                .filter_by(pharmacy_id=pharmacy_id, medicine_id=med.id, batch_no=row.batch_no)
                .first()
            )
            prev_qty = batch.quantity if batch else 0
            if batch:
                batch.quantity = row.quantity
                batch.expiry_date = row.expiry_date
                batch.as_of = row.recorded_at
            else:
                batch = StockBatch(
                    pharmacy_id=pharmacy_id,
                    medicine_id=med.id,
                    batch_no=row.batch_no,
                    quantity=row.quantity,
                    expiry_date=row.expiry_date,
                    as_of=row.recorded_at,
                )
                db.add(batch)
                db.flush()

            record_stock_transaction(
                db,
                pharmacy_id=pharmacy_id,
                medicine_id=med.id,
                stock_batch_id=batch.id,
                transaction_type="INGEST_SYNC",
                quantity_delta=row.quantity - prev_qty,
                balance_after=row.quantity,
                reference_id=log.id,
                notes=f"Ingested from {payload.source_file or 'batch'}",
            )
            if row.quantity > 0:
                restocked_medicine_ids.add(med.id)

            for s in row.daily_sales:
                existing_sale = (
                    db.query(SalesDaily)
                    .filter_by(pharmacy_id=pharmacy_id, medicine_id=med.id, sale_date=s.date)
                    .first()
                )
                if existing_sale:
                    existing_sale.units_sold = s.units_sold
                    existing_sale.open_flag = s.pharmacy_open
                    existing_sale.stockout_flag = s.stockout
                else:
                    db.add(
                        SalesDaily(
                            pharmacy_id=pharmacy_id,
                            medicine_id=med.id,
                            sale_date=s.date,
                            units_sold=s.units_sold,
                            open_flag=s.pharmacy_open,
                            stockout_flag=s.stockout,
                        )
                    )

            accepted += 1
        except Exception as exc:
            rejected += 1
            errors.append(IngestRowError(row_id=row.row_id, code="ROW_ERROR", message=str(exc)[:300]))

    pharmacy = db.get(Pharmacy, pharmacy_id)
    if pharmacy:
        pharmacy.last_sync_at = datetime.now(timezone.utc)
        db.add(pharmacy)

    log.accepted_rows = accepted
    log.rejected_rows = rejected
    log.unmatched_rows = unmatched
    log.review_rows = review
    log.errors = [e.model_dump() for e in errors]
    if rejected > 0 and accepted == 0:
        log.status = "FAILED"
    elif rejected > 0 or unmatched > 0 or review > 0:
        log.status = "PARTIAL"
    else:
        log.status = "PROCESSED"

    log_audit(
        db,
        actor_type=actor_type,
        actor_id=actor_id,
        action="INGEST_BATCH",
        entity_type="ingest_log",
        entity_id=log.id,
        pharmacy_id=pharmacy_id,
        payload={
            "file_hash": payload.file_hash,
            "accepted": accepted,
            "rejected": rejected,
            "unmatched": unmatched,
            "review": review,
        },
    )
    db.commit()
    db.refresh(log)

    for med_id in restocked_medicine_ids:
        trigger_notifications_for_medicine(db, pharmacy_id=pharmacy_id, medicine_id=med_id)
    reconcile_pharmacy_alerts(db, pharmacy_id=pharmacy_id)

    return IngestBatchResponse(
        ingest_id=log.id,
        status=log.status,
        total_rows=log.total_rows,
        accepted_rows=accepted,
        rejected_rows=rejected,
        unmatched_rows=unmatched,
        review_rows=review,
        duplicate=False,
        errors=errors,
    )


@router.post("/batch", response_model=IngestBatchResponse)
def ingest_batch(
    payload: IngestBatchRequest,
    db: Session = Depends(get_db),
    key=Depends(get_connector_pharmacy),
):
    return _process_ingest_batch(
        db,
        pharmacy_id=key.pharmacy_id,
        payload=payload,
        actor_type="CONNECTOR",
        actor_id=key.id,
    )


@router.post("/csv", response_model=IngestBatchResponse)
async def ingest_csv(
    file: UploadFile = File(...),
    pharmacy_id: Optional[str] = Form(default=None),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
):
    """Upload a BillingA / BillingB / generic CSV inventory & sales export."""
    resolved_pharmacy_id: Optional[str] = None
    actor_type = "USER"
    actor_id = ""

    if x_api_key:
        rec = (
            db.query(PharmacyApiKey)
            .filter_by(key_hash=hash_api_key(x_api_key), is_active=True)
            .first()
        )
        if not rec:
            raise HTTPException(status_code=401, detail="Invalid API key")
        rec.last_used_at = datetime.now(timezone.utc)
        resolved_pharmacy_id = rec.pharmacy_id
        actor_type = "CONNECTOR"
        actor_id = rec.id
    elif credentials and credentials.credentials:
        try:
            claims = decode_token(credentials.credentials)
            user_id = claims.get("sub")
        except Exception as exc:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials") from exc
        user = db.get(User, user_id) if user_id else None
        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        if pharmacy_id:
            require_pharmacy_access(
                pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "PHARMACY_STAFF", "ADMIN"}
            )
            resolved_pharmacy_id = pharmacy_id
        else:
            membership = db.query(PharmacyUser).filter_by(user_id=user.id).first()
            if membership:
                resolved_pharmacy_id = membership.pharmacy_id
            elif user.role == "ADMIN":
                first_ph = db.query(Pharmacy).filter_by(is_active=True).first()
                resolved_pharmacy_id = first_ph.id if first_ph else None
        if not resolved_pharmacy_id:
            raise HTTPException(status_code=400, detail="pharmacy_id is required")
        actor_id = user.id
    else:
        raise HTTPException(status_code=401, detail="Authentication or X-API-Key required")

    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded file exceeds maximum allowed size ({settings.max_upload_bytes} bytes).",
        )
    batch_req = parse_inventory_csv(data, source_file=file.filename)
    return _process_ingest_batch(
        db,
        pharmacy_id=resolved_pharmacy_id,
        payload=batch_req,
        actor_type=actor_type,
        actor_id=actor_id,
    )


@router.get("/status")
def ingest_status(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    key=Depends(get_connector_pharmacy),
):
    rows = (
        db.query(IngestLog)
        .filter_by(pharmacy_id=key.pharmacy_id)
        .order_by(IngestLog.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "file_hash": r.file_hash,
            "source_file": r.source_file,
            "status": r.status,
            "total_rows": r.total_rows,
            "accepted_rows": r.accepted_rows,
            "rejected_rows": r.rejected_rows,
            "unmatched_rows": r.unmatched_rows,
            "review_rows": r.review_rows,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/sync-now")
def trigger_manual_sync(
    pharmacy_id: Optional[str] = Body(default=None, embed=True),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    resolved_pid = pharmacy_id
    if not resolved_pid:
        m = db.query(PharmacyUser).filter_by(user_id=user.id).first()
        resolved_pid = m.pharmacy_id if m else None
    if not resolved_pid and user.role == "ADMIN":
        ph = db.query(Pharmacy).filter_by(is_active=True).first()
        resolved_pid = ph.id if ph else None
    if not resolved_pid:
        raise HTTPException(status_code=400, detail="pharmacy_id is required")
    require_pharmacy_access(
        resolved_pid, user, db, allowed_roles={"PHARMACY_OWNER", "PHARMACY_STAFF", "ADMIN"}
    )
    pharmacy = db.get(Pharmacy, resolved_pid)
    if not pharmacy:
        raise HTTPException(status_code=404, detail="Pharmacy not found")

    now = datetime.now(timezone.utc)
    records = db.query(StockBatch).filter_by(pharmacy_id=resolved_pid).count()
    sig = hashlib.sha256(f"sync-now:{resolved_pid}:{now.isoformat()}".encode("utf-8")).hexdigest()[:32]
    log = IngestLog(
        pharmacy_id=resolved_pid,
        file_hash=sig,
        source_file="manual-sync",
        status="PROCESSED",
        total_rows=records,
        accepted_rows=records,
        rejected_rows=0,
        unmatched_rows=0,
        review_rows=0,
        errors=[],
    )
    db.add(log)
    pharmacy.last_sync_at = now
    log_audit(
        db,
        actor_type="USER",
        actor_id=user.id,
        action="MANUAL_SYNC_TRIGGERED",
        entity_type="ingest_log",
        entity_id=log.id,
        pharmacy_id=resolved_pid,
        payload={"records": records},
    )
    db.commit()
    db.refresh(log)
    reconcile_pharmacy_alerts(db, pharmacy_id=resolved_pid)
    return {
        "id": log.id,
        "at": log.created_at.isoformat(),
        "records": records,
        "errors": 0,
        "durationSec": 2,
        "status": "success",
    }


@router.get("/status/pharmacy/{pharmacy_id}")
def ingest_status_for_pharmacy(
    pharmacy_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_pharmacy_access(pharmacy_id, user, db)
    rows = (
        db.query(IngestLog)
        .filter_by(pharmacy_id=pharmacy_id)
        .order_by(IngestLog.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "file_hash": r.file_hash,
            "source_file": r.source_file,
            "status": r.status,
            "total_rows": r.total_rows,
            "accepted_rows": r.accepted_rows,
            "rejected_rows": r.rejected_rows,
            "unmatched_rows": r.unmatched_rows,
            "review_rows": r.review_rows,
            "errors": r.errors or [],
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
