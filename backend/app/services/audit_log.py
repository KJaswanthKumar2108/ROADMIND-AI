"""Audit trail logging service."""

from sqlalchemy.orm import Session
from backend.app.models import AuditLog


def record_audit_log(
    db: Session,
    action: str,
    details: str,
    project_id: int | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    actor: str = "system",
) -> AuditLog:
    entry = AuditLog(
        project_id=project_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor=actor,
        details=details,
    )
    db.add(entry)
    db.flush()
    return entry
