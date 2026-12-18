
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_current_user, require_pharmacy_access
from app.models.entities import AuditLog, User

router = APIRouter(prefix="/pharmacies", tags=["audit"])

@router.get("/{pharmacy_id}/audit")
def get_audit(
    pharmacy_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_pharmacy_access(pharmacy_id, user, db, allowed_roles={"PHARMACY_OWNER", "ADMIN"})
    rows = (
        db.query(AuditLog)
        .filter(AuditLog.pharmacy_id == pharmacy_id)
        .order_by(AuditLog.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [{"id": r.id, "action": r.action, "actor_type": r.actor_type, "actor_id": r.actor_id, "entity_type": r.entity_type, "entity_id": r.entity_id, "payload": r.payload, "created_at": r.created_at.isoformat()} for r in rows]
