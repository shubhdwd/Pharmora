
from sqlalchemy.orm import Session
from app.models.entities import AuditLog

def log_audit(db: Session, *, actor_type: str, actor_id: str | None, action: str, entity_type: str, entity_id: str | None = None, pharmacy_id: str | None = None, payload: dict | None = None):
    rec = AuditLog(actor_type=actor_type, actor_id=actor_id, action=action, entity_type=entity_type, entity_id=entity_id, pharmacy_id=pharmacy_id, payload=payload)
    db.add(rec)
    return rec
