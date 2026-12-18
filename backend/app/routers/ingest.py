
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timezone
from app.database import get_db
from app.dependencies import get_connector_pharmacy, get_current_user, require_pharmacy_access
from app.models.entities import IngestLog, StockBatch, SalesDaily, MedicineMatchReview, Pharmacy, User
from app.schemas.ingest import IngestBatchRequest, IngestBatchResponse, IngestRowError
from app.services.matching import match_medicine
from app.services.audit import log_audit
from app.utils.normalize import normalize_text

router = APIRouter(prefix="/ingest", tags=["ingest"])

@router.post("/batch", response_model=IngestBatchResponse)
def ingest_batch(payload: IngestBatchRequest, db: Session = Depends(get_db), key=Depends(get_connector_pharmacy)):
    pharmacy_id = key.pharmacy_id
    existing = db.query(IngestLog).filter_by(pharmacy_id=pharmacy_id, file_hash=payload.file_hash).first()
    if existing:
        return IngestBatchResponse(ingest_id=existing.id, status="DUPLICATE", total_rows=existing.total_rows, accepted_rows=existing.accepted_rows, rejected_rows=existing.rejected_rows, unmatched_rows=existing.unmatched_rows, review_rows=existing.review_rows, duplicate=True, existing_ingest_id=existing.id, errors=existing.errors or [])
    log = IngestLog(pharmacy_id=pharmacy_id, file_hash=payload.file_hash, source_file=payload.source_file, status="PROCESSED", total_rows=len(payload.rows))
    db.add(log)
    db.flush()

    errors = []
    accepted = rejected = unmatched = review = 0
    for row in payload.rows:
        try:
            mr = match_medicine(db, row.medicine_name, salt=row.salt, strength=row.strength, form=row.form)
            if mr.status == "NEEDS_REVIEW":
                review += 1
                db.add(MedicineMatchReview(pharmacy_id=pharmacy_id, ingest_log_id=log.id, raw_name=row.medicine_name, normalized_name=normalize_text(row.medicine_name), strength=row.strength, dosage_form=row.form, candidates=mr.candidates, status="NEEDS_REVIEW"))
                errors.append(IngestRowError(row_id=row.row_id, code="NEEDS_REVIEW", message=f"Uncertain match (score={mr.score:.1f}); queued for review"))
                continue
            if mr.status != "AUTO_MATCHED" or not mr.medicine:
                unmatched += 1
                db.add(MedicineMatchReview(pharmacy_id=pharmacy_id, ingest_log_id=log.id, raw_name=row.medicine_name, normalized_name=normalize_text(row.medicine_name), strength=row.strength, dosage_form=row.form, candidates=mr.candidates, status="UNMATCHED"))
                errors.append(IngestRowError(row_id=row.row_id, code="UNMATCHED", message="Medicine could not be matched safely"))
                continue

            med = mr.medicine
            # upsert stock batch
            batch = db.query(StockBatch).filter_by(pharmacy_id=pharmacy_id, medicine_id=med.id, batch_no=row.batch_no).first()
            if batch:
                batch.quantity = row.quantity
                batch.expiry_date = row.expiry_date
                batch.as_of = row.recorded_at
            else:
                db.add(StockBatch(pharmacy_id=pharmacy_id, medicine_id=med.id, batch_no=row.batch_no, quantity=row.quantity, expiry_date=row.expiry_date, as_of=row.recorded_at))

            for s in row.daily_sales:
                existing_sale = db.query(SalesDaily).filter_by(pharmacy_id=pharmacy_id, medicine_id=med.id, sale_date=s.date).first()
                if existing_sale:
                    existing_sale.units_sold = s.units_sold
                    existing_sale.open_flag = s.pharmacy_open
                    existing_sale.stockout_flag = s.stockout
                else:
                    db.add(SalesDaily(pharmacy_id=pharmacy_id, medicine_id=med.id, sale_date=s.date, units_sold=s.units_sold, open_flag=s.pharmacy_open, stockout_flag=s.stockout))

            accepted += 1
        except Exception as e:
            rejected += 1
            errors.append(IngestRowError(row_id=row.row_id, code="ROW_ERROR", message=str(e)[:300]))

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

    log_audit(db, actor_type="CONNECTOR", actor_id=key.id, action="INGEST_BATCH", entity_type="ingest_log", entity_id=log.id, pharmacy_id=pharmacy_id, payload={"file_hash": payload.file_hash, "accepted": accepted, "rejected": rejected, "unmatched": unmatched, "review": review})
    db.commit()
    db.refresh(log)
    return IngestBatchResponse(ingest_id=log.id, status=log.status, total_rows=log.total_rows, accepted_rows=accepted, rejected_rows=rejected, unmatched_rows=unmatched, review_rows=review, duplicate=False, errors=errors)

@router.get("/status")
def ingest_status(limit: int = 20, db: Session = Depends(get_db), key=Depends(get_connector_pharmacy)):
    rows = db.query(IngestLog).filter_by(pharmacy_id=key.pharmacy_id).order_by(IngestLog.created_at.desc()).limit(min(limit,100)).all()
    return [{"id": r.id, "file_hash": r.file_hash, "source_file": r.source_file, "status": r.status, "total_rows": r.total_rows, "accepted_rows": r.accepted_rows, "rejected_rows": r.rejected_rows, "unmatched_rows": r.unmatched_rows, "review_rows": r.review_rows, "created_at": r.created_at.isoformat()} for r in rows]

@router.get("/status/pharmacy/{pharmacy_id}")
def ingest_status_for_pharmacy(pharmacy_id: str, limit: int = 20, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_pharmacy_access(pharmacy_id, user, db)
    rows = db.query(IngestLog).filter_by(pharmacy_id=pharmacy_id).order_by(IngestLog.created_at.desc()).limit(min(limit,100)).all()
    return [{"id": r.id, "file_hash": r.file_hash, "source_file": r.source_file, "status": r.status, "total_rows": r.total_rows, "accepted_rows": r.accepted_rows, "rejected_rows": r.rejected_rows, "unmatched_rows": r.unmatched_rows, "review_rows": r.review_rows, "created_at": r.created_at.isoformat()} for r in rows]
