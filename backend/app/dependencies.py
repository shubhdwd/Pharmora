
from fastapi import Depends, HTTPException, status, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import JWTError
from app.database import get_db
from app.models.entities import User, PharmacyUser, PharmacyApiKey
from app.utils.security import decode_token, hash_api_key
from app.config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    cred_exc = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication credentials")
    try:
        payload = decode_token(token)
        user_id: str | None = payload.get("sub")
        if not user_id:
            raise cred_exc
    except JWTError:
        raise cred_exc
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise cred_exc
    return user

def require_roles(*roles: str):
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return user
    return dep

def require_pharmacy_access(pharmacy_id: str, user: User, db: Session, allowed_roles: set[str] | None = None):
    if user.role == "ADMIN":
        return
    membership = db.query(PharmacyUser).filter_by(pharmacy_id=pharmacy_id, user_id=user.id).first()
    if not membership:
        raise HTTPException(status_code=403, detail="No access to this pharmacy")
    if allowed_roles and membership.role not in allowed_roles and user.role not in allowed_roles:
        raise HTTPException(status_code=403, detail="Insufficient pharmacy role")

def get_connector_pharmacy(
    db: Session = Depends(get_db),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
):
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing X-API-Key")
    key_hash = hash_api_key(x_api_key)
    rec = db.query(PharmacyApiKey).filter_by(key_hash=key_hash, is_active=True).first()
    if not rec:
        raise HTTPException(status_code=401, detail="Invalid API key")
    from datetime import datetime, timezone
    rec.last_used_at = datetime.now(timezone.utc)
    db.add(rec)
    db.commit()
    return rec
