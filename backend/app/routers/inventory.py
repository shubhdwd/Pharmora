from datetime import date, datetime, timedelta, timezone
import hashlib
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_pharmacy_access
from app.models.base import StockTransaction
from app.models.entities import IngestLog, MedicineMaster, Pharmacy, SalesDaily, StockBatch, User
from app.services.alert_service import reconcile_pharmacy_alerts
from app.services.audit import log_audit
from app.services.ledger_service import record_stock_transaction
from app.services.notification_service import trigger_notifications_for_medicine
from app.services.stock import confidence_for, estimate_stock

router = APIRouter(prefix="/pharmacies", tags=["inventory"])


class ManualStockUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    medicine_id: Optional[str] = None
    quantity: Optional[int] = 0
    status: Optional[str] = None
    batch_no: Optional[str] = None
    expiry_date: Optional[date] = None
    as_of: Optional[str] = None
    transaction_type: str = "MANUAL_ADJUSTMENT"
    notes: Optional[str] = None


class BatchQuantityAdjustRequest(BaseModel):
    quantity: int = Field(ge=0)
    notes: Optional[str] = None


class BatchImportItem(BaseModel):
    medicine_id: str
    batch_no: str
    quantity: int = Field(ge=0)
    expiry: date


class BatchImportRequest(BaseModel):
    source_file: str = "manual-csv-import.csv"
    batches: list[BatchImportItem] = Field(default_factory=list)


@router.get("/{pharmacy_id}/inventory")
def get_inventory(
    pharmacy_id: str,
    q: str | None = None,
    include_expired: bool = False,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_pharmacy_access(pharmacy_id, user, db)
    pharmacy = db.get(Pharmacy, pharmacy_id)
    if not pharmacy:
        raise HTTPException(status_code=404, detail="Pharmacy not found")

    med_ids_subq = (
        select(StockBatch.medicine_id)
        .where(StockBatch.pharmacy_id == pharmacy_id)
        .distinct()
    )
    med_query = db.query(MedicineMaster).filter(MedicineMaster.id.in_(med_ids_subq))
    if q:
        like = f"%{q.lower()}%"
        med_query = med_query.filter(
            (MedicineMaster.brand_name.ilike(like))
            | (MedicineMaster.generic_name.ilike(like))
            | (MedicineMaster.salt_composition.ilike(like))
        )

    meds = (
        med_query.order_by(MedicineMaster.brand_name.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    items = []
    for med in meds:
        est = estimate_stock(pharmacy_id, med.id, db)
        if est["physical_qty"] == 0 and est["last_as_of"] is None:
            continue
        conf = confidence_for(pharmacy, med.id, db, est["status"])
        batches = []
        for b in est["batches"]:
            if not include_expired and b.expiry_date and b.expiry_date < datetime.now(timezone.utc).date():
                continue
            batches.append(
                {
                    "id": b.id,
                    "batch_no": b.batch_no,
                    "qty": b.quantity,
                    "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
                    "as_of": b.as_of.isoformat() if b.as_of else None,
                    "is_quarantined": b.is_quarantined,
                }
            )
        items.append(
            {
                "medicine_id": med.id,
                "brand_name": med.brand_name,
                "generic_name": med.generic_name,
                "salt_composition": med.salt_composition,
                "strength": med.strength,
                "dosage_form": med.dosage_form,
                "total_quantity": est["total_qty"],
                "physical_quantity": est["physical_qty"],
                "reserved_quantity": est["reserved_qty"],
                "est_quantity": est["est_quantity"],
                "status": est["status"],
                "confidence": conf["confidence"],
                "confidence_label": conf["confidence_label"],
                "last_sync_at": conf["last_sync_at"].isoformat() if conf["last_sync_at"] else None,
                "explanation": est["explanation"] + " | " + conf["explanation"],
                "batches": batches,
            }
        )
    return {"pharmacy_id": pharmacy_id, "count": len(items), "items": items}


@router.post("/{pharmacy_id}/stock/manual")
def manual_stock_update(
    pharmacy_id: str,
    payload: ManualStockUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_pharmacy_access(
        pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "PHARMACY_STAFF", "ADMIN"}
    )
    pharmacy = db.get(Pharmacy, pharmacy_id)
    if not pharmacy:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    if not payload.medicine_id:
        raise HTTPException(status_code=400, detail="medicine_id is required")
    if payload.quantity is None or payload.quantity < 0:
        raise HTTPException(status_code=400, detail="quantity must be >= 0")

    medicine_id = payload.medicine_id
    quantity = payload.quantity
    status = payload.status
    batch_no = str(payload.batch_no or "MANUAL")[:100]

    as_of = datetime.now(timezone.utc)
    if payload.as_of:
        try:
            as_of = datetime.fromisoformat(str(payload.as_of).replace("Z", "+00:00"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid as_of datetime") from exc

    med = db.get(MedicineMaster, medicine_id)
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")

    batch = (
        db.query(StockBatch)
        .filter_by(pharmacy_id=pharmacy_id, medicine_id=medicine_id, batch_no=batch_no)
        .first()
    )
    if status == "OUT_OF_STOCK":
        quantity = 0

    prev_qty = batch.quantity if batch else 0
    if batch:
        batch.quantity = quantity
        batch.as_of = as_of
        if payload.expiry_date is not None:
            batch.expiry_date = payload.expiry_date
    else:
        batch = StockBatch(
            pharmacy_id=pharmacy_id,
            medicine_id=medicine_id,
            batch_no=batch_no,
            quantity=quantity,
            expiry_date=payload.expiry_date,
            as_of=as_of,
        )
        db.add(batch)
        db.flush()

    record_stock_transaction(
        db,
        pharmacy_id=pharmacy_id,
        medicine_id=medicine_id,
        stock_batch_id=batch.id,
        transaction_type=payload.transaction_type,
        quantity_delta=quantity - prev_qty,
        balance_after=quantity,
        notes=payload.notes or f"Manual stock update ({batch_no})",
    )

    pharmacy.last_sync_at = as_of
    pharmacy.sync_mode = "MANUAL"
    audit_entity_id = batch.id if batch and batch.id else f"{pharmacy_id}:{medicine_id}"[:255]
    log_audit(
        db,
        actor_type="USER",
        actor_id=user.id,
        action="MANUAL_STOCK_UPDATE",
        entity_type="stock_batch",
        entity_id=audit_entity_id,
        pharmacy_id=pharmacy_id,
        payload={
            "medicine_id": medicine_id,
            "batch_no": batch_no,
            "quantity": quantity,
            "previous_quantity": prev_qty,
            "status": status,
            "transaction_type": payload.transaction_type,
        },
    )
    db.commit()

    if quantity > 0:
        trigger_notifications_for_medicine(db, pharmacy_id=pharmacy_id, medicine_id=medicine_id)
    reconcile_pharmacy_alerts(db, pharmacy_id=pharmacy_id, medicine_ids=[medicine_id])

    return {
        "message": "updated",
        "pharmacy_id": pharmacy_id,
        "medicine_id": medicine_id,
        "status": status,
        "quantity": quantity,
        "batch_id": batch.id,
        "as_of": as_of.isoformat(),
    }


@router.get("/{pharmacy_id}/sales")
def get_sales_history(
    pharmacy_id: str,
    medicine_id: Optional[str] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Retrieve daily sales history and daily totals for pharmacy dashboard charts."""
    require_pharmacy_access(pharmacy_id, user, db)
    since = date.today() - timedelta(days=days)

    stmt = (
        select(SalesDaily, MedicineMaster.brand_name)
        .join(MedicineMaster, SalesDaily.medicine_id == MedicineMaster.id)
        .where(
            SalesDaily.pharmacy_id == pharmacy_id,
            SalesDaily.sale_date >= since,
        )
    )
    count_stmt = (
        select(func.count())
        .select_from(SalesDaily)
        .where(
            SalesDaily.pharmacy_id == pharmacy_id,
            SalesDaily.sale_date >= since,
        )
    )
    daily_stmt = (
        select(
            SalesDaily.sale_date,
            func.coalesce(func.sum(SalesDaily.units_sold), 0).label("total_units"),
        )
        .where(
            SalesDaily.pharmacy_id == pharmacy_id,
            SalesDaily.sale_date >= since,
        )
    )
    if medicine_id:
        stmt = stmt.where(SalesDaily.medicine_id == medicine_id)
        count_stmt = count_stmt.where(SalesDaily.medicine_id == medicine_id)
        daily_stmt = daily_stmt.where(SalesDaily.medicine_id == medicine_id)

    total = int(db.scalar(count_stmt) or 0)
    rows = db.execute(
        stmt.order_by(SalesDaily.sale_date.desc()).offset(offset).limit(limit)
    ).all()
    daily_rows = db.execute(
        daily_stmt.group_by(SalesDaily.sale_date).order_by(SalesDaily.sale_date.asc())
    ).all()

    return {
        "pharmacy_id": pharmacy_id,
        "days": days,
        "total": total,
        "daily_totals": [
            {"date": r.sale_date.isoformat(), "units_sold": int(r.total_units or 0)}
            for r in daily_rows
        ],
        "items": [
            {
                "medicine_id": s.medicine_id,
                "brand_name": brand_name,
                "sale_date": s.sale_date.isoformat(),
                "units_sold": s.units_sold,
                "open_flag": s.open_flag,
                "stockout_flag": s.stockout_flag,
            }
            for s, brand_name in rows
        ],
    }


@router.get("/{pharmacy_id}/transactions")
def get_stock_transactions(
    pharmacy_id: str,
    medicine_id: Optional[str] = Query(default=None),
    transaction_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Retrieve auditable stock transaction ledger for a pharmacy."""
    require_pharmacy_access(pharmacy_id, user, db)
    stmt = select(StockTransaction).where(StockTransaction.pharmacy_id == pharmacy_id)
    count_stmt = (
        select(func.count())
        .select_from(StockTransaction)
        .where(StockTransaction.pharmacy_id == pharmacy_id)
    )
    if medicine_id:
        stmt = stmt.where(StockTransaction.medicine_id == medicine_id)
        count_stmt = count_stmt.where(StockTransaction.medicine_id == medicine_id)
    if transaction_type:
        stmt = stmt.where(StockTransaction.transaction_type == transaction_type)
        count_stmt = count_stmt.where(StockTransaction.transaction_type == transaction_type)

    total = int(db.scalar(count_stmt) or 0)
    txs = db.scalars(
        stmt.order_by(StockTransaction.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return {
        "pharmacy_id": pharmacy_id,
        "total": total,
        "items": [
            {
                "id": t.id,
                "medicine_id": t.medicine_id,
                "stock_batch_id": t.stock_batch_id,
                "transaction_type": t.transaction_type,
                "quantity_delta": t.quantity_delta,
                "balance_after": t.balance_after,
                "reference_id": t.reference_id,
                "notes": t.notes,
                "created_at": t.created_at.isoformat(),
            }
            for t in txs
        ],
    }


@router.patch("/{pharmacy_id}/batches/{batch_id}")
def adjust_batch_quantity(
    pharmacy_id: str,
    batch_id: str,
    payload: BatchQuantityAdjustRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_pharmacy_access(
        pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "PHARMACY_STAFF", "ADMIN"}
    )
    batch = db.get(StockBatch, batch_id)
    if not batch or batch.pharmacy_id != pharmacy_id:
        raise HTTPException(status_code=404, detail="Stock batch not found")

    prev_qty = batch.quantity
    now = datetime.now(timezone.utc)
    batch.quantity = payload.quantity
    batch.as_of = now

    record_stock_transaction(
        db,
        pharmacy_id=pharmacy_id,
        medicine_id=batch.medicine_id,
        stock_batch_id=batch.id,
        transaction_type="MANUAL_ADJUSTMENT",
        quantity_delta=payload.quantity - prev_qty,
        balance_after=payload.quantity,
        notes=payload.notes or f"Adjusted batch {batch.batch_no}",
    )
    pharmacy = db.get(Pharmacy, pharmacy_id)
    if pharmacy:
        pharmacy.last_sync_at = now
    log_audit(
        db,
        actor_type="USER",
        actor_id=user.id,
        action="BATCH_QUANTITY_ADJUSTED",
        entity_type="stock_batch",
        entity_id=batch.id,
        pharmacy_id=pharmacy_id,
        payload={
            "medicine_id": batch.medicine_id,
            "previous_quantity": prev_qty,
            "quantity": payload.quantity,
        },
    )
    db.commit()
    if payload.quantity > 0:
        trigger_notifications_for_medicine(
            db, pharmacy_id=pharmacy_id, medicine_id=batch.medicine_id
        )
    reconcile_pharmacy_alerts(db, pharmacy_id=pharmacy_id, medicine_ids=[batch.medicine_id])
    return {
        "id": batch.id,
        "medicine_id": batch.medicine_id,
        "batch_no": batch.batch_no,
        "quantity": batch.quantity,
        "expiry": batch.expiry_date.isoformat() if batch.expiry_date else None,
    }


@router.post("/{pharmacy_id}/stock/import-batches")
def import_validated_batches(
    pharmacy_id: str,
    payload: BatchImportRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_pharmacy_access(
        pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "PHARMACY_STAFF", "ADMIN"}
    )
    pharmacy = db.get(Pharmacy, pharmacy_id)
    if not pharmacy:
        raise HTTPException(status_code=404, detail="Pharmacy not found")

    now = datetime.now(timezone.utc)
    raw_sig = f"{pharmacy_id}:{now.isoformat()}:{len(payload.batches)}"
    file_hash = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()[:32]
    log = IngestLog(
        pharmacy_id=pharmacy_id,
        file_hash=file_hash,
        source_file=payload.source_file,
        status="PROCESSED",
        total_rows=len(payload.batches),
    )
    db.add(log)
    db.flush()

    accepted = 0
    rejected = 0
    created_batches = []
    restocked_meds: set[str] = set()

    for row in payload.batches:
        med = db.get(MedicineMaster, row.medicine_id)
        if not med:
            rejected += 1
            continue
        batch = (
            db.query(StockBatch)
            .filter_by(pharmacy_id=pharmacy_id, medicine_id=med.id, batch_no=row.batch_no)
            .first()
        )
        prev_qty = batch.quantity if batch else 0
        if batch:
            batch.quantity = row.quantity
            batch.expiry_date = row.expiry
            batch.as_of = now
        else:
            batch = StockBatch(
                pharmacy_id=pharmacy_id,
                medicine_id=med.id,
                batch_no=row.batch_no,
                quantity=row.quantity,
                expiry_date=row.expiry,
                as_of=now,
            )
            db.add(batch)
            db.flush()
        record_stock_transaction(
            db,
            pharmacy_id=pharmacy_id,
            medicine_id=med.id,
            stock_batch_id=batch.id,
            transaction_type="CSV_IMPORT",
            quantity_delta=row.quantity - prev_qty,
            balance_after=row.quantity,
            reference_id=log.id,
            notes=f"CSV session import ({payload.source_file})",
        )
        created_batches.append(
            {
                "id": batch.id,
                "medicineId": batch.medicine_id,
                "batchNo": batch.batch_no,
                "quantity": batch.quantity,
                "expiry": batch.expiry_date.isoformat() if batch.expiry_date else None,
            }
        )
        if row.quantity > 0:
            restocked_meds.add(med.id)
        accepted += 1

    log.accepted_rows = accepted
    log.rejected_rows = rejected
    log.status = "PARTIAL" if rejected > 0 and accepted > 0 else "FAILED" if accepted == 0 and rejected > 0 else "PROCESSED"
    pharmacy.last_sync_at = now
    db.commit()

    for mid in restocked_meds:
        trigger_notifications_for_medicine(db, pharmacy_id=pharmacy_id, medicine_id=mid)
    reconcile_pharmacy_alerts(db, pharmacy_id=pharmacy_id)

    return {
        "ingest_id": log.id,
        "accepted": accepted,
        "rejected": rejected,
        "batches": created_batches,
    }
