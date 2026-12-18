import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.entities import Pharmacy, PharmacyUser, User
from app.schemas.auth import (
    LoginRequest,
    OtpSendRequest,
    OtpVerifyRequest,
    OtpVerifyResponse,
    PharmacySignupRequest,
    PharmacySignupResponse,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.audit import log_audit
from app.services.geo_service import coords_for_location
from app.services.otp_service import DEMO_OTP, issue_otp, verify_otp_code
from app.utils.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if not settings.allow_public_registration:
        raise HTTPException(status_code=403, detail="Public registration is disabled")
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")
    # Bootstrap: allow first account to be ADMIN. After bootstrap, block self-registration as ADMIN.
    if payload.role.value == "ADMIN":
        has_any_user = db.query(User.id).first() is not None
        if has_any_user:
            raise HTTPException(status_code=403, detail="ADMIN registration is restricted after bootstrap")
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User inactive")
    token = create_access_token(subject=user.id, role=user.role)
    return TokenResponse(access_token=token, expires_in=settings.access_token_expire_minutes * 60, user=user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/otp/send")
def send_otp(payload: OtpSendRequest):
    raw = (payload.email or payload.phone or "").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Email or phone is required")
    code, email_sent, email_error = issue_otp(raw)
    response: dict[str, object] = {
        "ok": True,
        "expires_in": settings.otp_ttl_seconds,
        "email_sent": email_sent,
    }
    if email_error:
        response["delivery_note"] = email_error
    if settings.demo_enabled and not email_sent:
        response["demo_otp"] = code
        response["demo_fixed_otp"] = DEMO_OTP
    return response


@router.post("/otp/check")
def check_otp(payload: OtpVerifyRequest):
    """Verify an email/phone OTP during sign-up without logging in or provisioning."""
    destination = (payload.email or payload.phone or "").strip()
    if not destination:
        raise HTTPException(status_code=400, detail="Email or phone is required")
    return {"ok": verify_otp_code(destination, payload.otp)}


def _name_from_email(email: str) -> str:
    local = email.split("@", 1)[0]
    parts = [p for p in re.split(r"[._-]+", local) if p]
    return " ".join(p.capitalize() for p in parts) if parts else "Pharmora User"


def _resolve_or_provision_demo_pharmacy(db: Session, user: User) -> tuple[Pharmacy, bool]:
    membership = db.query(PharmacyUser).filter_by(user_id=user.id).first()
    if membership:
        ph = db.get(Pharmacy, membership.pharmacy_id)
        if ph and ph.is_active:
            onboarded = bool(ph.settings_json and ph.settings_json.get("onboarded", True))
            return ph, onboarded

    # Try linking demo pharmacy (Shree Medico / ph-00) or first active seeded pharmacy
    ph = db.get(Pharmacy, "ph-00") or db.query(Pharmacy).filter_by(is_active=True).order_by(Pharmacy.created_at.asc()).first()
    if ph is None:
        ph = Pharmacy(
            id="ph-00",
            name="Shree Medico",
            license_no="MH-THN-XXXXXX",
            phone="+91 98200 11200",
            address="Shop 7, Gandhare Road, Kalyan West, 421301",
            city="Kalyan",
            area="Kalyan West",
            pincode="421301",
            lat=19.2403,
            lng=73.1305,
            geom_wkt="POINT(73.1305 19.2403)",
            opening_hours={"opensAt": "08:30", "closesAt": "22:30", "open24h": False},
            billing_software="Marg-style ERP",
            sync_mode="CONNECTOR",
            consent_given=True,
        )
        db.add(ph)
        db.flush()
    db.add(PharmacyUser(pharmacy_id=ph.id, user_id=user.id, role="PHARMACY_OWNER"))
    db.flush()
    return ph, True


@router.post("/otp/verify", response_model=OtpVerifyResponse)
def verify_otp(payload: OtpVerifyRequest, db: Session = Depends(get_db)):
    destination = (payload.email or payload.phone or "").strip()
    if not destination or not verify_otp_code(destination, payload.otp):
        return OtpVerifyResponse(ok=False)

    email_raw = (payload.email or "").strip().lower()
    if not email_raw and payload.phone:
        digits = re.sub(r"\D+", "", payload.phone) or "9000000000"
        email_raw = f"user.{digits}@patient.pharmora.local"
    if not email_raw:
        raise HTTPException(status_code=400, detail="Email or phone is required")

    user = db.query(User).filter(User.email == email_raw).first()
    target_role = "PATIENT" if payload.portal == "patient" else "PHARMACY_OWNER"
    if not user:
        user = User(
            email=email_raw,
            password_hash=hash_password("DemoPass123!"),
            full_name=_name_from_email(email_raw),
            role=target_role,
            is_active=True,
        )
        db.add(user)
        db.flush()

    pharmacy_id: str | None = None
    onboarded = True
    if payload.portal != "patient":
        if user.role == "PATIENT":
            user.role = "PHARMACY_OWNER"
        membership = db.query(PharmacyUser).filter_by(user_id=user.id).first()
        if membership:
            ph = db.get(Pharmacy, membership.pharmacy_id)
            if not ph or not ph.is_active:
                raise HTTPException(status_code=403, detail="Pharmacy account is inactive.")
            onboarded = bool(ph.settings_json and ph.settings_json.get("onboarded", True))
            pharmacy_id = ph.id
        elif email_raw in ("rajesh@shreemedico.in", "demo@pharmora.in"):
            ph, onboarded = _resolve_or_provision_demo_pharmacy(db, user)
            pharmacy_id = ph.id
        else:
            raise HTTPException(
                status_code=404,
                detail="No pharmacy registered for this email. Please Sign up first.",
            )

    db.commit()
    db.refresh(user)
    token = create_access_token(subject=user.id, role=user.role)
    return OtpVerifyResponse(
        ok=True,
        access_token=token,
        expires_in=settings.access_token_expire_minutes * 60,
        pharmacy_id=pharmacy_id,
        onboarded=onboarded,
        user=UserOut.model_validate(user),
    )


@router.post("/register-pharmacy", response_model=PharmacySignupResponse, status_code=201)
def register_pharmacy(payload: PharmacySignupRequest, db: Session = Depends(get_db)):
    if not settings.allow_public_registration:
        raise HTTPException(status_code=403, detail="Public registration is disabled")

    email_lower = payload.email.lower()
    user = db.query(User).filter(User.email == email_lower).first()
    if user:
        if not verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=409, detail="Email already registered")
    else:
        user = User(
            email=email_lower,
            password_hash=hash_password(payload.password),
            full_name=payload.owner_name.strip(),
            role="PHARMACY_OWNER",
            is_active=True,
        )
        db.add(user)
        db.flush()

    lat, lng = coords_for_location(db, area=payload.area, city=payload.city, pincode=payload.pincode)
    full_addr = ", ".join(
        [p for p in [payload.address.strip(), payload.area, payload.city, payload.state] if p]
    )
    if payload.pincode:
        full_addr = f"{full_addr} - {payload.pincode}"

    lic = (payload.license_no or "").strip() or None
    if lic and db.query(Pharmacy).filter_by(license_no=lic).first():
        lic = f"{lic}-{user.id[:6]}"

    settings_init = {
        "pharmacyName": payload.shop_name.strip(),
        "address": full_addr,
        "licence": lic or "Pending verification",
        "opensAt": payload.opens_at,
        "closesAt": payload.closes_at,
        "software": payload.billing_software,
        "method": "folder",
        "folder": "D:\\Marg\\Export\\Stock",
        "schedule": "hourly",
        "notify": {"inApp": True, "sms": False, "whatsapp": True},
        "sharing": {"availability": True, "surplus": True, "demand": True},
        "staff": [{"id": f"st-{user.id[:6]}", "name": payload.owner_name.strip(), "role": "Owner"}],
        "onboarded": True,
    }

    ph = Pharmacy(
        name=payload.shop_name.strip(),
        license_no=lic,
        phone=payload.phone,
        address=full_addr,
        city=payload.city or "Kalyan",
        area=payload.area or payload.city or "Kalyan West",
        pincode=payload.pincode,
        lat=lat,
        lng=lng,
        geom_wkt=f"POINT({lng} {lat})",
        opening_hours={"opensAt": payload.opens_at, "closesAt": payload.closes_at, "open24h": False},
        settings_json=settings_init,
        billing_software=payload.billing_software,
        sync_mode="CONNECTOR",
        consent_given=True,
    )
    db.add(ph)
    db.flush()
    db.add(PharmacyUser(pharmacy_id=ph.id, user_id=user.id, role="PHARMACY_OWNER"))
    log_audit(
        db,
        actor_type="USER",
        actor_id=user.id,
        action="PHARMACY_SIGNUP",
        entity_type="pharmacy",
        entity_id=ph.id,
        pharmacy_id=ph.id,
        payload={"shop_name": ph.name, "pincode": ph.pincode},
    )
    db.commit()
    if settings.is_postgres and ph.lat is not None and ph.lng is not None:
        try:
            db.execute(
                text(
                    "UPDATE pharmacies SET geom = ST_SetSRID(ST_MakePoint(:lng,:lat),4326)::geography WHERE id=:id"
                ),
                {"lng": ph.lng, "lat": ph.lat, "id": ph.id},
            )
            db.commit()
        except Exception:
            db.rollback()
    db.refresh(user)
    db.refresh(ph)
    token = create_access_token(subject=user.id, role=user.role)
    return PharmacySignupResponse(
        access_token=token,
        expires_in=settings.access_token_expire_minutes * 60,
        pharmacy_id=ph.id,
        user=UserOut.model_validate(user),
    )
