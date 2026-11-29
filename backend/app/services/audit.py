"""Append-only audit log.

Rules: ``details`` holds identifiers, flags and reasons only — never medical content.
Denied events are committed immediately (``commit=True``) because the request that
triggered them is about to fail.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.enums import AuditOutcome, Role
from app.models.system import AuditLog
from app.models.user import User


class AuditAction:
    """Catalogue of audit action names (``<domain>.<verb>``)."""

    AUTH_REGISTER = "auth.register"
    AUTH_LOGIN = "auth.login"
    AUTH_LOGIN_FAILED = "auth.login_failed"
    AUTH_LOGOUT = "auth.logout"
    USER_UPDATE = "user.update"
    USER_PASSWORD_CHANGE = "user.password_change"  # noqa: S105 - action name, not a secret
    USER_DELETE = "user.delete"

    DOCUMENT_UPLOAD = "document.upload"
    DOCUMENT_UPDATE = "document.update"
    DOCUMENT_DOWNLOAD = "document.download"
    DOCUMENT_DELETE = "document.delete"

    AI_NAVIGATOR = "ai.navigator"
    AI_DOCUMENT_SUMMARY = "ai.document_summary"
    AI_CONSULTATION_PREP = "ai.consultation_prep"

    GRANT_CREATE = "sharing.grant.create"
    GRANT_UPDATE = "sharing.grant.update"
    GRANT_REVOKE = "sharing.grant.revoke"

    SHARED_PATIENT_VIEW = "shared.patient.view"
    SHARED_DOCUMENT_VIEW = "shared.document.view"
    SHARED_DOCUMENT_DOWNLOAD = "shared.document.download"
    SHARED_PREPARATION_VIEW = "shared.preparation.view"
    SHARED_FOLLOWUP_VIEW = "shared.followup.view"
    SHARED_CAREPLAN_CREATE = "shared.careplan.create"

    ACCESS_DENIED = "access.denied"

    ADMIN_USER_UPDATE = "admin.user.update"
    ADMIN_DOCTOR_VERIFICATION = "admin.doctor.verification"
    ADMIN_CENTER_CREATE = "admin.center.create"
    ADMIN_CENTER_UPDATE = "admin.center.update"
    ADMIN_CENTER_DEACTIVATE = "admin.center.deactivate"
    ADMIN_CENTER_VERIFICATION = "admin.center.verification"
    ADMIN_SERVICE_CREATE = "admin.service.create"
    ADMIN_SERVICE_UPDATE = "admin.service.update"
    ADMIN_SERVICE_DEACTIVATE = "admin.service.deactivate"


def record(
    db: Session,
    *,
    action: str,
    actor: User | None = None,
    outcome: AuditOutcome = AuditOutcome.success,
    resource_type: str | None = None,
    resource_id: int | None = None,
    patient_id: int | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
    actor_role: Role | None = None,
    commit: bool = False,
) -> AuditLog:
    """Add an audit entry to the session (and commit it when ``commit=True``)."""
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_role=actor.role if actor else actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_id=patient_id,
        outcome=outcome,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    if commit:
        db.commit()
    return entry


def record_denied(
    db: Session,
    *,
    actor: User | None,
    reason: str,
    resource_type: str | None = None,
    resource_id: int | None = None,
    patient_id: int | None = None,
    ip_address: str | None = None,
    attempted_action: str | None = None,
) -> AuditLog:
    """Commit an ``access.denied`` entry right away (the request is about to fail)."""
    db.rollback()  # never commit half-done work together with the denial
    details: dict[str, Any] = {"reason": reason}
    if attempted_action:
        details["attempted_action"] = attempted_action
    return record(
        db,
        action=AuditAction.ACCESS_DENIED,
        actor=actor,
        outcome=AuditOutcome.denied,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_id=patient_id,
        details=details,
        ip_address=ip_address,
        commit=True,
    )
