
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.database import get_db
from app.dependencies import get_current_user, require_pharmacy_access
from app.models.entities import Pharmacy, MedicineMaster, StockBatch, User
from app.services.stock import estimate_stock, confidence_for
from app.services.audit import log_audit

router = APIRouter(prefix="/pharmacies", tags=["inventory"])

@router.get("/{pharmacy_id}/inventory")
def get_inventory(pharmacy_id: str, q: str | None = None, include_expired: bool = False, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_pharmacy_access(pharmacy_id, user, db)
    pharmacy = db.get(Pharmacy, pharmacy_id)
    if not pharmacy:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    med_query = db.query(MedicineMaster)
    if q:
        like = f"%{q.lower()}%"
        med_query = med_query.filter((MedicineMaster.brand_name.ilike(like)) | (MedicineMaster.generic_name.ilike(like)))
    meds = med_query.all()
    items = []
    for med in meds:
        est = estimate_stock(pharmacy_id, med.id, db)
        if est["total_qty"] == 0 and est["last_as_of"] is None:
            continue
        conf = confidence_for(pharmacy, med.id, db, est["status"])
        batches = []
        for b in est["batches"]:
            if not include_expired and b.expiry_date and b.expiry_date < datetime.now(timezone.utc).date():
                continue
            batches.append({"batch_no": b.batch_no, "qty": b.quantity, "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None, "as_of": b.as_of.isoformat() if b.as_of else None, "is_quarantined": b.is_quarantined})
        items.append({
            "medicine_id": med.id,
            "brand_name": med.brand_name,
            "generic_name": med.generic_name,
            "salt_composition": med.salt_composition,
            "strength": med.strength,
            "dosage_form": med.dosage_form,
            "total_quantity": est["total_qty"],
            "est_quantity": est["est_quantity"],
            "status": est["status"],
            "confidence": conf["confidence"],
            "confidence_label": conf["confidence_label"],
            "last_sync_at": conf["last_sync_at"].isoformat() if conf["last_sync_at"] else None,
            "explanation": est["explanation"] + " | " + conf["explanation"],
            "batches": batches,
        })
    return {"pharmacy_id": pharmacy_id, "count": len(items), "items": items}

@router.post("/{pharmacy_id}/stock/manual")
def manual_stock_update(pharmacy_id: str, payload: dict, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_pharmacy_access(pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "PHARMACY_STAFF", "ADMIN"})
    pharmacy = db.get(Pharmacy, pharmacy_id)
    if not pharmacy:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    medicine_id = payload.get("medicine_id")
    if not medicine_id:
        raise HTTPException(status_code=400, detail="medicine_id is required")
    status = payload.get("status")
    try:
        quantity = int(payload.get("quantity", 0))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="quantity must be an integer")
    if quantity < 0:
        raise HTTPException(status_code=400, detail="quantity must be >= 0")
    batch_no = str(payload.get("batch_no") or "MANUAL")[:100]
    as_of = datetime.now(timezone.utc)
    if payload.get("as_of"):
        try:
            as_of = datetime.fromisoformat(str(payload["as_of"]).replace("Z","+00:00"))
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid as_of datetime")
    med = db.get(MedicineMaster, medicine_id)
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    batch = db.query(StockBatch).filter_by(pharmacy_id=pharmacy_id, medicine_id=medicine_id, batch_no=batch_no).first()
    if status == "OUT_OF_STOCK":
        quantity = 0
    if batch:
        batch.quantity = quantity
        batch.as_of = as_of
    else:
        batch = StockBatch(pharmacy_id=pharmacy_id, medicine_id=medicine_id, batch_no=batch_no, quantity=quantity, expiry_date=None, as_of=as_of)
        db.add(batch)
        db.flush()  # ensures batch.id exists for audit entity_id
    pharmacy.last_sync_at = as_of
    pharmacy.sync_mode = "MANUAL"
    audit_entity_id = batch.id if batch and batch.id else f"{pharmacy_id}:{medicine_id}"[:255]
    log_audit(db, actor_type="USER", actor_id=user.id, action="MANUAL_STOCK_UPDATE", entity_type="stock_batch", entity_id=audit_entity_id, pharmacy_id=pharmacy_id, payload={**payload, "medicine_id": medicine_id, "batch_no": batch_no, "quantity": quantity, "status": status})
    db.commit()
    return {"message": "updated", "pharmacy_id": pharmacy_id, "medicine_id": medicine_id, "status": status, "quantity": quantity, "batch_id": batch.id, "as_of": as_of.isoformat()}
