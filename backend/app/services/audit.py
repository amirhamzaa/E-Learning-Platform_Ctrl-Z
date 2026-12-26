"""Audit logging service for security, authentication, and state change events."""

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.models.user import AuditLog

logger = logging.getLogger(__name__)


def log_security_event(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    actor_user_id: int | None = None,
    actor_role: str | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuditLog:
    """Record an audit trail entry in the audit_logs table."""
    audit_entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_state=before_state,
        after_state=after_state,
        ip_address=ip_address,
        user_agent=user_agent[:255] if user_agent else None,
    )
    db.add(audit_entry)
    db.flush()
    logger.info(
        "AUDIT: action=%s entity=%s:%s actor=%s:%s",
        action,
        entity_type,
        entity_id,
        actor_role,
        actor_user_id,
    )
    return audit_entry
