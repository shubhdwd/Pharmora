from datetime import datetime, timezone
import hashlib
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_pharmacy_access
from app.models.entities import (
    MedicineAlias,
    MedicineMaster,
    MedicineMatchReview,
    StockBatch,
    User,
)
from app.schemas.medicine import (
    AliasCreate,
    BarcodeScanRequest,
    BarcodeScanResponse,
    MatchReviewConfirm,
    MedicineCreate,
    MedicineOut,
    MedicineSuggestItem,
)
from app.services.audit import log_audit
from app.services.matching import match_medicine
from app.utils.normalize import normalize_salt, normalize_text

router = APIRouter(prefix="/medicines", tags=["medicines"])


@router.post("", response_model=MedicineOut, status_code=201)
def create_medicine(payload: MedicineCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role not in ("ADMIN", "PHARMACY_OWNER", "PHARMACY_STAFF"):
        raise HTTPException(status_code=403, detail="Only ADMIN or pharmacy users can create medicines")
    canon = normalize_salt(payload.salt_composition)
    brand_clean = payload.brand_name.strip()
    strength_clean = payload.strength.strip()
    form_clean = payload.dosage_form.strip().lower()
    existing = (
        db.query(MedicineMaster)
        .filter(
            MedicineMaster.salt_composition_canonical == canon,
            MedicineMaster.strength == strength_clean,
            MedicineMaster.dosage_form == form_clean,
            MedicineMaster.brand_name.ilike(brand_clean),
        )
        .first()
    )
    if existing:
        return existing

    m = MedicineMaster(
        brand_name=brand_clean,
        generic_name=payload.generic_name,
        salt_composition=payload.salt_composition.strip(),
        salt_composition_canonical=canon,
        strength=strength_clean,
        dosage_form=form_clean,
        pack_size=payload.pack_size,
        category=payload.category,
        manufacturer=payload.manufacturer,
        unit_cost=payload.unit_cost,
        barcode=payload.barcode,
        criticality=payload.criticality,
        restricted_substitution=payload.restricted_substitution,
    )
    db.add(m)
    db.flush()
    db.add(
        MedicineAlias(
            alias_text=m.brand_name,
            alias_normalized=normalize_text(m.brand_name),
            medicine_id=m.id,
            source="CATALOG",
            confirmed=True,
        )
    )
    if m.generic_name:
        db.add(
            MedicineAlias(
                alias_text=m.generic_name,
                alias_normalized=normalize_text(m.generic_name),
                medicine_id=m.id,
                source="CATALOG",
                confirmed=True,
            )
        )
    db.commit()
    db.refresh(m)
    return m


@router.get("", response_model=list[MedicineOut])
def list_medicines(
    q: str | None = None,
    critical: bool | None = None,
    category: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(MedicineMaster)
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(
            (MedicineMaster.brand_name.ilike(like))
            | (MedicineMaster.generic_name.ilike(like))
            | (MedicineMaster.salt_composition.ilike(like))
        )
    if critical is True:
        query = query.filter(MedicineMaster.criticality == "CRITICAL")
    elif critical is False:
        query = query.filter(MedicineMaster.criticality != "CRITICAL")
    if category:
        query = query.filter(MedicineMaster.category.ilike(category))
    return query.order_by(MedicineMaster.brand_name).offset(offset).limit(limit).all()


@router.get("/suggest", response_model=list[MedicineSuggestItem])
def suggest_medicines(q: str = Query(min_length=1), limit: int = 10, db: Session = Depends(get_db)):
    result = match_medicine(db, q, limit=limit)
    items = []
    seen = set()
    like = f"%{q.lower()}%"
    direct = (
        db.query(MedicineMaster)
        .filter(
            (MedicineMaster.brand_name.ilike(like))
            | (MedicineMaster.generic_name.ilike(like))
            | (MedicineMaster.salt_composition.ilike(like))
        )
        .limit(limit)
        .all()
    )
    for m in direct:
        seen.add(m.id)
        items.append(
            MedicineSuggestItem(
                medicine_id=m.id,
                brand_name=m.brand_name,
                salt_composition=m.salt_composition,
                strength=m.strength,
                dosage_form=m.dosage_form,
                category=m.category,
                manufacturer=m.manufacturer,
                criticality=m.criticality,
                restricted_substitution=m.restricted_substitution,
                score=99.0,
            )
        )
    for c in result.candidates:
        if c["medicine_id"] in seen:
            continue
        seen.add(c["medicine_id"])
        med = db.get(MedicineMaster, c["medicine_id"])
        items.append(
            MedicineSuggestItem(
                medicine_id=c["medicine_id"],
                brand_name=c["brand_name"],
                salt_composition=c["salt_composition"],
                strength=c["strength"],
                dosage_form=c["dosage_form"],
                category=med.category if med else None,
                manufacturer=med.manufacturer if med else None,
                criticality=med.criticality if med else "NORMAL",
                restricted_substitution=c["restricted_substitution"],
                score=float(c["score"]) / 100.0,
            )
        )
    return items[:limit]


@router.post("/aliases", status_code=201)
def create_alias(payload: AliasCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role not in ("ADMIN", "PHARMACY_OWNER", "PHARMACY_STAFF"):
        raise HTTPException(status_code=403, detail="Not allowed")
    med = db.get(MedicineMaster, payload.medicine_id)
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    norm = normalize_text(payload.alias_text)
    existing = db.query(MedicineAlias).filter_by(alias_normalized=norm, medicine_id=payload.medicine_id).first()
    if existing:
        return {"message": "alias_exists", "id": existing.id}
    a = MedicineAlias(
        alias_text=payload.alias_text,
        alias_normalized=norm,
        medicine_id=payload.medicine_id,
        source=payload.source,
        confirmed=payload.confirmed,
    )
    db.add(a)
    db.commit()
    return {"id": a.id, "message": "created"}


@router.get("/match-review")
def list_match_reviews(
    status: str = "NEEDS_REVIEW",
    pharmacy_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(MedicineMatchReview)
    if pharmacy_id:
        require_pharmacy_access(pharmacy_id, user, db)
        q = q.filter(MedicineMatchReview.pharmacy_id == pharmacy_id)
    elif user.role != "ADMIN":
        from app.models.entities import PharmacyUser

        ids = [m.pharmacy_id for m in db.query(PharmacyUser).filter_by(user_id=user.id).all()]
        q = q.filter(MedicineMatchReview.pharmacy_id.in_(ids or ["none"]))
    if status:
        q = q.filter(MedicineMatchReview.status == status)
    rows = q.order_by(MedicineMatchReview.created_at.desc()).offset(offset).limit(limit).all()
    return [
        {
            "id": r.id,
            "pharmacy_id": r.pharmacy_id,
            "raw_name": r.raw_name,
            "normalized_name": r.normalized_name,
            "strength": r.strength,
            "dosage_form": r.dosage_form,
            "candidates": r.candidates,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/match-review/{review_id}/confirm")
def confirm_match_review(review_id: str, payload: MatchReviewConfirm, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = db.get(MedicineMatchReview, review_id)
    if not r:
        raise HTTPException(status_code=404, detail="Review not found")
    require_pharmacy_access(r.pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "PHARMACY_STAFF", "ADMIN"})
    med = db.get(MedicineMaster, payload.medicine_id)
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    r.status = "CONFIRMED"
    r.resolved_medicine_id = med.id
    r.resolved_at = datetime.now(timezone.utc)
    if payload.save_alias:
        norm = normalize_text(r.raw_name)
        exists = db.query(MedicineAlias).filter_by(alias_normalized=norm, medicine_id=med.id).first()
        if not exists:
            db.add(
                MedicineAlias(
                    alias_text=r.raw_name,
                    alias_normalized=norm,
                    medicine_id=med.id,
                    source="MANUAL_REVIEW",
                    confirmed=True,
                )
            )
    log_audit(
        db,
        actor_type="USER",
        actor_id=user.id,
        action="MATCH_REVIEW_CONFIRMED",
        entity_type="medicine_match_review",
        entity_id=r.id,
        pharmacy_id=r.pharmacy_id,
        payload={"medicine_id": med.id},
    )
    db.commit()
    return {"message": "confirmed", "review_id": r.id, "medicine_id": med.id}


@router.post("/barcode-scan", response_model=BarcodeScanResponse)
def scan_barcode(payload: BarcodeScanRequest, db: Session = Depends(get_db)):
    med = None
    code = (payload.barcode or "").strip()
    if code:
        med = (
            db.query(MedicineMaster)
            .filter(
                (MedicineMaster.barcode == code)
                | (MedicineMaster.id == code)
                | (MedicineMaster.brand_name.ilike(f"%{code}%"))
            )
            .first()
        )
    if med is None and payload.pharmacy_id:
        batch = db.query(StockBatch).filter(StockBatch.pharmacy_id == payload.pharmacy_id).first()
        if batch:
            med = db.get(MedicineMaster, batch.medicine_id)
    if med is None:
        med = db.query(MedicineMaster).order_by(MedicineMaster.brand_name.asc()).first()
    if med is None:
        raise HTTPException(status_code=404, detail="No medicines in catalog")

    digest = hashlib.sha256((med.id + med.brand_name).encode("utf-8")).hexdigest()[:4].upper()
    return BarcodeScanResponse(
        medicine=MedicineOut.model_validate(med),
        suggested_batch_no=f"BC-{digest}",
    )


@router.get("/{medicine_id}", response_model=MedicineOut)
def get_medicine(medicine_id: str, db: Session = Depends(get_db)):
    med = db.get(MedicineMaster, medicine_id)
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found")
    return med
