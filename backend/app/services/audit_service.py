from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models.base import AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: str,
    pharmacy_id: Optional[str] = None,
    actor_type: str = "PHARMACY",
    actor_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    """Append an audit log entry inside the caller's database transaction."""
    resolved_actor_id = actor_id or pharmacy_id
    entry = AuditLog(
        pharmacy_id=pharmacy_id,
        actor_type=actor_type.upper(),
        actor_id=resolved_actor_id[:64] if resolved_actor_id else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        payload=details,
    )
    db.add(entry)
    return entry
