
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.database import get_db
from app.dependencies import get_current_user, require_pharmacy_access, require_roles
from app.models.entities import Pharmacy, PharmacyUser, User, PharmacyApiKey
from app.schemas.pharmacy import PharmacyCreate, PharmacyUpdate, PharmacyOut, PharmacyUserCreate, ConnectorKeyOut
from app.utils.security import generate_api_key, hash_api_key
from app.services.audit import log_audit
from app.config import settings

router = APIRouter(prefix="/pharmacies", tags=["pharmacies"])

def _geom_wkt(lat: float | None, lng: float | None) -> str | None:
    if lat is None or lng is None:
        return None
    return f"POINT({lng} {lat})"

def _apply_geom(db: Session, pharmacy: Pharmacy):
    # When running on Postgres with PostGIS, also set real geom column if present.
    if settings.is_postgres and pharmacy.lat is not None and pharmacy.lng is not None:
        try:
            db.execute(
                # geom column may exist from migration; update via raw SQL
                __import__('sqlalchemy').text(
                    "UPDATE pharmacies SET geom = ST_SetSRID(ST_MakePoint(:lng,:lat),4326)::geography WHERE id=:id"
                ),
                {"lng": pharmacy.lng, "lat": pharmacy.lat, "id": pharmacy.id},
            )
        except Exception:
            # geom column may not exist (SQLite/tests or pre-migration); ignore
            db.rollback()
            db.add(pharmacy)

@router.post("", response_model=PharmacyOut, status_code=201)
def create_pharmacy(payload: PharmacyCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role not in ("ADMIN", "PHARMACY_OWNER"):
        raise HTTPException(status_code=403, detail="Only ADMIN/PHARMACY_OWNER can create pharmacy")
    p = Pharmacy(**payload.model_dump(), geom_wkt=_geom_wkt(payload.lat, payload.lng))
    db.add(p)
    db.flush()
    db.add(PharmacyUser(pharmacy_id=p.id, user_id=user.id, role="PHARMACY_OWNER"))
    log_audit(db, actor_type="USER", actor_id=user.id, action="PHARMACY_CREATED", entity_type="pharmacy", entity_id=p.id, pharmacy_id=p.id, payload={"name": p.name})
    db.commit()
    _apply_geom(db, p)
    db.commit()
    db.refresh(p)
    return _out(p)

@router.get("", response_model=list[PharmacyOut])
def list_pharmacies(city: str | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Pharmacy)
    if user.role != "ADMIN":
        pharm_ids = [m.pharmacy_id for m in db.query(PharmacyUser).filter_by(user_id=user.id).all()]
        q = q.filter(Pharmacy.id.in_(pharm_ids or ["none"]))
    if city:
        q = q.filter(Pharmacy.city.ilike(city))
    return [_out(p) for p in q.order_by(Pharmacy.name).all()]

@router.get("/{pharmacy_id}", response_model=PharmacyOut)
def get_pharmacy(pharmacy_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_pharmacy_access(pharmacy_id, user, db)
    p = db.get(Pharmacy, pharmacy_id)
    if not p:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    return _out(p)

@router.patch("/{pharmacy_id}", response_model=PharmacyOut)
def update_pharmacy(pharmacy_id: str, payload: PharmacyUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_pharmacy_access(pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "ADMIN"})
    p = db.get(Pharmacy, pharmacy_id)
    if not p:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(p, k, v)
    if "lat" in data or "lng" in data:
        p.geom_wkt = _geom_wkt(p.lat, p.lng)
    log_audit(db, actor_type="USER", actor_id=user.id, action="PHARMACY_UPDATED", entity_type="pharmacy", entity_id=p.id, pharmacy_id=p.id, payload=data)
    db.commit()
    _apply_geom(db, p)
    db.commit()
    db.refresh(p)
    return _out(p)

@router.post("/{pharmacy_id}/users", status_code=201)
def add_pharmacy_user(pharmacy_id: str, payload: PharmacyUserCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_pharmacy_access(pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "ADMIN"})
    target = db.get(User, payload.user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    existing = db.query(PharmacyUser).filter_by(pharmacy_id=pharmacy_id, user_id=payload.user_id).first()
    if existing:
        raise HTTPException(status_code=409, detail="User already linked to pharmacy")
    m = PharmacyUser(pharmacy_id=pharmacy_id, user_id=payload.user_id, role=payload.role)
    db.add(m)
    db.commit()
    return {"message": "added", "membership_id": m.id}

@router.post("/{pharmacy_id}/connector-key", response_model=ConnectorKeyOut, status_code=201)
def create_connector_key(pharmacy_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_pharmacy_access(pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "ADMIN"})
    raw = generate_api_key()
    rec = PharmacyApiKey(pharmacy_id=pharmacy_id, key_hash=hash_api_key(raw), label="connector")
    db.add(rec)
    log_audit(db, actor_type="USER", actor_id=user.id, action="CONNECTOR_KEY_CREATED", entity_type="pharmacy_api_key", entity_id=rec.id, pharmacy_id=pharmacy_id)
    db.commit()
    db.refresh(rec)
    return ConnectorKeyOut(api_key=raw, key_id=rec.id, created_at=rec.created_at.isoformat())

def _out(p: Pharmacy) -> PharmacyOut:
    return PharmacyOut(
        id=p.id, name=p.name, license_no=p.license_no, phone=p.phone, address=p.address, city=p.city,
        pincode=p.pincode, lat=p.lat, lng=p.lng, opening_hours=p.opening_hours, billing_software=p.billing_software,
        sync_mode=p.sync_mode, consent_given=p.consent_given, last_sync_at=p.last_sync_at.isoformat() if p.last_sync_at else None,
        is_active=p.is_active,
    )
