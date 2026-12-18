from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.entities import Pharmacy, PharmacyUser, User

security_scheme = HTTPBearer(auto_error=False)


def create_access_token(
    pharmacy_id: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT token for a pharmacy."""
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload = {
        "sub": str(pharmacy_id),
        "pharmacy_id": str(pharmacy_id),
        "type": "pharmacy",
        "exp": expire,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_token_payload(token: str) -> dict[str, Any]:
    """Decode JWT token and return its claims payload."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
        )
        if payload.get("sub") is None and payload.get("pharmacy_id") is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
            )
        return payload
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials.",
        ) from exc


def _resolve_pharmacy_from_payload(
    db: Session,
    payload: dict[str, Any],
    x_pharmacy_id: Optional[str] = None,
) -> Pharmacy:
    """Resolve active Pharmacy from direct pharmacy token or Dev 1 User + PharmacyUser (supporting X-Pharmacy-Id)."""
    # Case A: Direct pharmacy token (e.g. unit test / service token)
    token_pharmacy_id = payload.get("pharmacy_id")
    if token_pharmacy_id or payload.get("type") == "pharmacy":
        pid = str(token_pharmacy_id or payload.get("sub"))
        pharmacy = db.get(Pharmacy, pid)
        if pharmacy is None or not pharmacy.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Pharmacy not found or inactive.",
            )
        if x_pharmacy_id and x_pharmacy_id != pharmacy.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No access to this pharmacy.",
            )
        return pharmacy

    # Case B: Dev 1 User JWT (sub = User.id)
    sub = payload.get("sub")
    if sub is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
    sub_str = str(sub)

    # Check if sub is directly a Pharmacy ID (legacy fallback)
    direct_pharmacy = db.get(Pharmacy, sub_str)
    if direct_pharmacy is not None:
        if not direct_pharmacy.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Pharmacy not found or inactive.",
            )
        if x_pharmacy_id and x_pharmacy_id != direct_pharmacy.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No access to this pharmacy.",
            )
        return direct_pharmacy

    user = db.get(User, sub_str)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive.",
        )

    if x_pharmacy_id:
        target = db.get(Pharmacy, x_pharmacy_id)
        if target is None or not target.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Pharmacy not found.",
            )
        if user.role != "ADMIN":
            membership = db.scalar(
                select(PharmacyUser).where(
                    PharmacyUser.pharmacy_id == x_pharmacy_id,
                    PharmacyUser.user_id == user.id,
                )
            )
            if membership is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="No access to this pharmacy.",
                )
        return target

    # No X-Pharmacy-Id header: resolve first active Pharmacy linked to user
    links = db.scalars(
        select(PharmacyUser)
        .where(PharmacyUser.user_id == user.id)
        .order_by(PharmacyUser.created_at.asc(), PharmacyUser.id.asc())
    ).all()
    for link in links:
        ph = db.get(Pharmacy, link.pharmacy_id)
        if ph is not None and ph.is_active:
            return ph

    if user.role == "ADMIN":
        first_ph = db.scalar(
            select(Pharmacy)
            .where(Pharmacy.is_active.is_(True))
            .order_by(Pharmacy.created_at.asc(), Pharmacy.id.asc())
        )
        if first_ph is not None:
            return first_ph
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active pharmacy found.",
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Pharmacy not found or inactive.",
    )


def get_current_pharmacy(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    x_pharmacy_id: Optional[str] = Header(default=None, alias="X-Pharmacy-Id"),
    db: Session = Depends(get_db),
) -> Pharmacy:
    """Authenticate and return the current active pharmacy (supports X-Pharmacy-Id)."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    payload = decode_token_payload(credentials.credentials)
    return _resolve_pharmacy_from_payload(db, payload, x_pharmacy_id=x_pharmacy_id)


def get_optional_pharmacy(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    x_pharmacy_id: Optional[str] = Header(default=None, alias="X-Pharmacy-Id"),
    db: Session = Depends(get_db),
) -> Optional[Pharmacy]:
    """Return authenticated pharmacy if Bearer token is provided, else None (anonymous)."""
    if credentials is None or not credentials.credentials:
        return None
    payload = decode_token_payload(credentials.credentials)
    return _resolve_pharmacy_from_payload(db, payload, x_pharmacy_id=x_pharmacy_id)
