
from fastapi import APIRouter, Body, Depends, HTTPException, Query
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
def list_pharmacies(
    city: str | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(Pharmacy)
    if user.role != "ADMIN":
        pharm_ids = [m.pharmacy_id for m in db.query(PharmacyUser).filter_by(user_id=user.id).all()]
        q = q.filter(Pharmacy.id.in_(pharm_ids or ["none"]))
    if city:
        q = q.filter(Pharmacy.city.ilike(city))
    return [_out(p) for p in q.order_by(Pharmacy.name).offset(offset).limit(limit).all()]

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

@router.get("/{pharmacy_id}/settings")
def get_pharmacy_settings(pharmacy_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_pharmacy_access(pharmacy_id, user, db)
    p = db.get(Pharmacy, pharmacy_id)
    if not p:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    hours = p.opening_hours if isinstance(p.opening_hours, dict) else {}
    saved = dict(p.settings_json) if isinstance(p.settings_json, dict) else {}
    defaults = {
        "pharmacyName": p.name,
        "address": p.address or "",
        "licence": p.license_no or "",
        "opensAt": str(hours.get("opensAt") or hours.get("open") or "08:30"),
        "closesAt": str(hours.get("closesAt") or hours.get("close") or "22:30"),
        "software": p.billing_software or "Marg-style ERP",
        "method": "folder",
        "folder": "D:\\Marg\\Export\\Stock",
        "schedule": "hourly",
        "notify": {"inApp": True, "sms": False, "whatsapp": True},
        "sharing": {"availability": True, "surplus": True, "demand": True},
        "staff": [{"id": "st-1", "name": user.full_name, "role": "Owner"}],
        "onboarded": True,
        "markedOut": {},
    }
    defaults.update(saved)
    defaults["pharmacyName"] = saved.get("pharmacyName") or p.name
    defaults["address"] = saved.get("address") or p.address or ""
    defaults["licence"] = saved.get("licence") or p.license_no or ""
    return defaults


@router.patch("/{pharmacy_id}/settings")
def update_pharmacy_settings(
    pharmacy_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_pharmacy_access(pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "PHARMACY_STAFF", "ADMIN"})
    p = db.get(Pharmacy, pharmacy_id)
    if not p:
        raise HTTPException(status_code=404, detail="Pharmacy not found")

    merged = dict(p.settings_json) if isinstance(p.settings_json, dict) else {}
    merged.update(payload)

    if payload.get("pharmacyName"):
        p.name = str(payload["pharmacyName"]).strip()
    if payload.get("address") is not None:
        p.address = str(payload["address"]).strip()
    if payload.get("licence"):
        lic = str(payload["licence"]).strip()
        existing_lic = db.query(Pharmacy).filter(Pharmacy.license_no == lic, Pharmacy.id != p.id).first()
        if not existing_lic:
            p.license_no = lic
    if payload.get("software"):
        p.billing_software = str(payload["software"])
    if payload.get("opensAt") or payload.get("closesAt"):
        hours = dict(p.opening_hours) if isinstance(p.opening_hours, dict) else {}
        if payload.get("opensAt"):
            hours["opensAt"] = str(payload["opensAt"])
        if payload.get("closesAt"):
            hours["closesAt"] = str(payload["closesAt"])
        p.opening_hours = hours
    if isinstance(payload.get("sharing"), dict) and "availability" in payload["sharing"]:
        p.consent_given = bool(payload["sharing"]["availability"])

    p.settings_json = merged
    log_audit(
        db,
        actor_type="USER",
        actor_id=user.id,
        action="PHARMACY_SETTINGS_UPDATED",
        entity_type="pharmacy",
        entity_id=p.id,
        pharmacy_id=p.id,
        payload={"keys": list(payload.keys())},
    )
    db.commit()
    db.refresh(p)
    return merged


@router.post("/{pharmacy_id}/disconnect")
def disconnect_pharmacy(
    pharmacy_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Revoke consent, deactivate connector API keys, and clear pharmacy sync state."""
    require_pharmacy_access(pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "ADMIN"})
    p = db.get(Pharmacy, pharmacy_id)
    if not p:
        raise HTTPException(status_code=404, detail="Pharmacy not found")

    revoked_keys = (
        db.query(PharmacyApiKey)
        .filter_by(pharmacy_id=pharmacy_id, is_active=True)
        .update({"is_active": False}, synchronize_session=False)
    )
    p.consent_given = False
    settings_copy = dict(p.settings_json) if isinstance(p.settings_json, dict) else {}
    settings_copy["onboarded"] = False
    settings_copy["disconnected"] = True
    p.settings_json = settings_copy

    log_audit(
        db,
        actor_type="USER",
        actor_id=user.id,
        action="PHARMACY_DISCONNECTED",
        entity_type="pharmacy",
        entity_id=p.id,
        pharmacy_id=p.id,
        payload={"revoked_keys": int(revoked_keys)},
    )
    db.commit()
    return {"ok": True, "pharmacy_id": p.id, "revoked_keys": int(revoked_keys), "consent_given": False}


def _out(p: Pharmacy) -> PharmacyOut:
    return PharmacyOut(
        id=p.id, name=p.name, license_no=p.license_no, phone=p.phone, address=p.address, city=p.city,
        area=p.area, pincode=p.pincode, lat=p.lat, lng=p.lng, opening_hours=p.opening_hours,
        settings_json=p.settings_json, billing_software=p.billing_software,
        sync_mode=p.sync_mode, consent_given=p.consent_given, last_sync_at=p.last_sync_at.isoformat() if p.last_sync_at else None,
        is_active=p.is_active,
    )
