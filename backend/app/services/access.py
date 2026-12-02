"""Authorization for cross-user access (doctor / caregiver reading a patient's data).

This module is the ONLY place where grant rules are evaluated. Every helper:
* re-evaluates the grant at request time (revocation / expiry take effect immediately),
* records a committed ``access.denied`` audit entry before refusing,
* records a success audit entry (committed) when access is granted.

Refusals that would reveal whether a resource exists use 404.
"""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import utcnow
from app.models.enums import AuditOutcome, PreparationStatus, Role
from app.models.records import ConsultationPreparation, MedicalDocument
from app.models.sharing import AccessPermission
from app.models.user import User
from app.services import audit
from app.services.audit import AuditAction

GRANTEE_ROLES = (Role.doctor, Role.caregiver)


def active_grants_query(*, patient_id: int | None = None, grantee_id: int | None = None):
    """SELECT of active grants (not revoked, not expired), optionally filtered."""
    now = utcnow()
    stmt = select(AccessPermission).where(
        AccessPermission.revoked_at.is_(None),
        or_(AccessPermission.expires_at.is_(None), AccessPermission.expires_at > now),
    )
    if patient_id is not None:
        stmt = stmt.where(AccessPermission.patient_id == patient_id)
    if grantee_id is not None:
        stmt = stmt.where(AccessPermission.grantee_id == grantee_id)
    return stmt.order_by(AccessPermission.created_at.desc())


def get_active_grant(db: Session, *, patient_id: int, grantee_id: int) -> AccessPermission | None:
    return db.scalars(
        active_grants_query(patient_id=patient_id, grantee_id=grantee_id).limit(1)
    ).first()


def is_eligible_grantee(user: User) -> bool:
    """Doctors must be verified by an administrator; caregivers just need an active account."""
    if not user.is_active:
        return False
    if user.role == Role.caregiver:
        return True
    return user.is_verified_doctor


def _deny(
    db: Session,
    grantee: User,
    *,
    status: int,
    code: str,
    message: str,
    reason: str,
    action: str,
    patient_id: int | None = None,
    resource_type: str | None = None,
    resource_id: int | None = None,
    ip_address: str | None = None,
) -> AppError:
    audit.record_denied(
        db,
        actor=grantee,
        reason=reason,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_id=patient_id,
        ip_address=ip_address,
        attempted_action=action,
    )
    return AppError(status, code, message)


def require_grant(
    db: Session,
    grantee: User,
    patient_id: int,
    *,
    action: str = AuditAction.SHARED_PATIENT_VIEW,
    ip_address: str | None = None,
    record_success: bool = True,
) -> AccessPermission:
    """Return the active grant ``patient → grantee`` or raise 404 ``no_active_grant``."""
    _check_grantee(db, grantee, action=action, patient_id=patient_id, ip_address=ip_address)
    grant = get_active_grant(db, patient_id=patient_id, grantee_id=grantee.id)
    if grant is None:
        raise _deny(
            db,
            grantee,
            status=404,
            code="no_active_grant",
            message="Aucun accès actif à ce dossier.",
            reason="no_active_grant",
            action=action,
            patient_id=patient_id,
            ip_address=ip_address,
        )
    if record_success:
        audit.record(
            db,
            action=action,
            actor=grantee,
            resource_type="patient",
            resource_id=patient_id,
            patient_id=patient_id,
            details={"grant_id": grant.id},
            ip_address=ip_address,
            commit=True,
        )
    return grant


def _ever_granted(db: Session, *, patient_id: int, grantee_id: int) -> bool:
    """Whether the patient ever granted this person access (active, expired or revoked)."""
    stmt = select(AccessPermission.id).where(
        AccessPermission.patient_id == patient_id, AccessPermission.grantee_id == grantee_id
    )
    return db.scalars(stmt.limit(1)).first() is not None


def _check_grantee(
    db: Session,
    grantee: User,
    *,
    action: str,
    patient_id: int | None,
    ip_address: str | None,
) -> None:
    """Role and verification checks shared by every grantee access path."""
    if grantee.role not in GRANTEE_ROLES:
        raise _deny(
            db,
            grantee,
            status=403,
            code="forbidden_role",
            message="Cette action est réservée aux médecins et aux aidants.",
            reason="role_not_grantee",
            action=action,
            patient_id=patient_id,
            ip_address=ip_address,
        )
    if not is_eligible_grantee(grantee):
        raise _deny(
            db,
            grantee,
            status=403,
            code="doctor_not_verified",
            message="Votre compte médecin doit être vérifié par un administrateur.",
            reason="grantee_not_eligible",
            action=action,
            patient_id=patient_id,
            ip_address=ip_address,
        )


def require_document_access(
    db: Session,
    grantee: User,
    document_id: int,
    *,
    download: bool = False,
    ip_address: str | None = None,
) -> tuple[MedicalDocument, AccessPermission]:
    """A document is visible only if it is listed in the active grant.

    Downloading the original file additionally needs ``can_download``.
    """
    action = AuditAction.SHARED_DOCUMENT_DOWNLOAD if download else AuditAction.SHARED_DOCUMENT_VIEW
    # Eligibility first, then one identical 404 for "missing" and "belongs to a patient who never
    # shared with you": no existence oracle on other patients' ids.
    _check_grantee(db, grantee, action=action, patient_id=None, ip_address=ip_address)
    document = db.get(MedicalDocument, document_id)
    not_found = dict(
        status=404,
        code="document_not_found",
        message="Document introuvable.",
        action=action,
        resource_type="document",
        resource_id=document_id,
        ip_address=ip_address,
    )
    if document is None:
        raise _deny(db, grantee, reason="document_missing", **not_found)
    if not _ever_granted(db, patient_id=document.patient_id, grantee_id=grantee.id):
        raise _deny(
            db, grantee, reason="no_grant_from_patient", patient_id=document.patient_id, **not_found
        )
    grant = require_grant(
        db, grantee, document.patient_id, action=action, ip_address=ip_address, record_success=False
    )
    if document.id not in grant.document_ids:
        raise _deny(
            db, grantee, reason="document_not_in_grant", patient_id=document.patient_id, **not_found
        )
    if download and not grant.can_download:
        raise _deny(
            db,
            grantee,
            status=403,
            code="download_not_permitted",
            message="Le patient n'a pas autorisé le téléchargement de ce document.",
            reason="download_not_permitted",
            action=action,
            patient_id=document.patient_id,
            resource_type="document",
            resource_id=document_id,
            ip_address=ip_address,
        )
    audit.record(
        db,
        action=action,
        actor=grantee,
        resource_type="document",
        resource_id=document.id,
        patient_id=document.patient_id,
        details={"grant_id": grant.id},
        ip_address=ip_address,
        commit=True,
    )
    return document, grant


def require_preparation_access(
    db: Session, grantee: User, preparation_id: int, *, ip_address: str | None = None
) -> tuple[ConsultationPreparation, AccessPermission]:
    """A preparation is visible only if listed in the active grant AND marked ``ready``."""
    action = AuditAction.SHARED_PREPARATION_VIEW
    _check_grantee(db, grantee, action=action, patient_id=None, ip_address=ip_address)
    prep = db.get(ConsultationPreparation, preparation_id)
    not_found = dict(
        status=404,
        code="preparation_not_found",
        message="Préparation introuvable.",
        action=action,
        resource_type="preparation",
        resource_id=preparation_id,
        ip_address=ip_address,
    )
    if prep is None:
        raise _deny(db, grantee, reason="preparation_missing", **not_found)
    if not _ever_granted(db, patient_id=prep.patient_id, grantee_id=grantee.id):
        raise _deny(
            db, grantee, reason="no_grant_from_patient", patient_id=prep.patient_id, **not_found
        )
    grant = require_grant(
        db, grantee, prep.patient_id, action=action, ip_address=ip_address, record_success=False
    )
    if prep.id not in grant.preparation_ids or prep.status != PreparationStatus.ready:
        raise _deny(
            db, grantee, reason="preparation_not_shared", patient_id=prep.patient_id, **not_found
        )
    audit.record(
        db,
        action=action,
        actor=grantee,
        resource_type="preparation",
        resource_id=prep.id,
        patient_id=prep.patient_id,
        details={"grant_id": grant.id},
        ip_address=ip_address,
        commit=True,
    )
    return prep, grant


def require_followup_access(
    db: Session, grantee: User, patient_id: int, *, ip_address: str | None = None
) -> AccessPermission:
    action = AuditAction.SHARED_FOLLOWUP_VIEW
    grant = require_grant(
        db, grantee, patient_id, action=action, ip_address=ip_address, record_success=False
    )
    if not grant.share_followup:
        raise _deny(
            db,
            grantee,
            status=403,
            code="followup_not_shared",
            message="Le patient n'a pas partagé son suivi.",
            reason="followup_not_shared",
            action=action,
            patient_id=patient_id,
            ip_address=ip_address,
        )
    audit.record(
        db,
        action=action,
        actor=grantee,
        resource_type="patient",
        resource_id=patient_id,
        patient_id=patient_id,
        details={"grant_id": grant.id},
        ip_address=ip_address,
        commit=True,
    )
    return grant


def require_careplan_write(
    db: Session, grantee: User, patient_id: int, *, ip_address: str | None = None
) -> AccessPermission:
    """Only verified doctors whose active grant has ``can_add_careplan`` may add follow-up items."""
    action = AuditAction.SHARED_CAREPLAN_CREATE
    grant = require_grant(
        db, grantee, patient_id, action=action, ip_address=ip_address, record_success=False
    )
    if grantee.role != Role.doctor or not grant.can_add_careplan:
        raise _deny(
            db,
            grantee,
            status=403,
            code="careplan_not_permitted",
            message="Vous n'êtes pas autorisé à ajouter des consignes de suivi pour ce patient.",
            reason="careplan_not_permitted",
            action=action,
            patient_id=patient_id,
            ip_address=ip_address,
        )
    return grant  # the caller records the success entry together with the created item


__all__ = [
    "AuditOutcome",
    "GRANTEE_ROLES",
    "active_grants_query",
    "get_active_grant",
    "is_eligible_grantee",
    "require_careplan_write",
    "require_document_access",
    "require_followup_access",
    "require_grant",
    "require_preparation_access",
]
