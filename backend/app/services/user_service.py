"""The signed-in user's own account: profile, password, deletion and access log."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password, verify_password
from app.models.enums import AuditOutcome, Role
from app.models.records import MedicalDocument
from app.models.system import AIInteraction, AuditLog
from app.models.user import PatientProfile, User
from app.schemas.admin import AuditLogOut
from app.schemas.auth import (
    AccountDeleteIn,
    PasswordChangeIn,
    PatientProfileUpdate,
    UserOut,
    UserUpdate,
)
from app.schemas.common import Page
from app.services import audit, storage
from app.services.audit import AuditAction
from app.services.rate_limit import get_login_limiter, too_many_attempts_error

logger = logging.getLogger("wassel.users")

_NOT_NULLABLE = ("full_name", "preferred_language")


# ---- shared helpers ---------------------------------------------------------------------------


def validation_error(field: str, message: str) -> AppError:
    """A 422 with the same envelope as request-validation errors."""
    return AppError(
        422,
        "validation_error",
        "Certaines informations sont invalides.",
        details=[{"field": field, "message": message}],
    )


def paginate(db: Session, stmt: Select[Any], *, limit: int, offset: int) -> tuple[list[Any], int]:
    """Rows of one page of ``stmt`` (already ordered) and the total row count."""
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = list(db.scalars(stmt.limit(limit).offset(offset)))
    return rows, total


def audit_page(db: Session, stmt: Select[Any], *, limit: int, offset: int) -> Page[AuditLogOut]:
    rows, total = paginate(
        db,
        stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()),
        limit=limit,
        offset=offset,
    )
    return Page[AuditLogOut](
        items=[AuditLogOut.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def _verify_reauthentication(
    db: Session, user: User, password: str, *, action: str, ip_address: str | None
) -> None:
    """Check the password of an already signed-in user (throttled like the login)."""
    limiter = get_login_limiter()
    retry_after = limiter.retry_after(user.email, None)
    reason = "too_many_attempts" if retry_after is not None else None
    if reason is None and not verify_password(password, user.password_hash):
        limiter.register_failure(user.email, None)
        reason = "invalid_current_password"
    if reason is not None:
        audit.record(
            db,
            action=action,
            actor=user,
            outcome=AuditOutcome.denied,
            resource_type="user",
            resource_id=user.id,
            details={"reason": reason},
            ip_address=ip_address,
            commit=True,
        )
        if retry_after is not None:
            raise too_many_attempts_error(retry_after)
        raise AppError(400, "invalid_current_password", "Le mot de passe actuel est incorrect.")
    limiter.register_success(user.email)


# ---- profile ----------------------------------------------------------------------------------


def _apply_patient_profile(user: User, payload: PatientProfileUpdate) -> list[str]:
    profile = user.patient_profile
    if profile is None:
        profile = PatientProfile(accessibility_needs=[])
        user.patient_profile = profile
    changes = payload.model_dump(mode="json", exclude_unset=True)
    for name, value in changes.items():
        if name == "accessibility_needs":
            value = list(dict.fromkeys(value or []))
        elif name == "city":
            value = value or None
        setattr(profile, name, value)
    return [f"patient_profile.{name}" for name in changes]


def update_profile(
    db: Session, user: User, payload: UserUpdate, *, ip_address: str | None
) -> UserOut:
    """PATCH semantics: only the fields present in the request are changed."""
    fields = payload.model_fields_set
    for name in _NOT_NULLABLE:
        if name in fields and getattr(payload, name) is None:
            raise validation_error(name, "Ce champ ne peut pas être vide.")
    wants_profile = "patient_profile" in fields and payload.patient_profile is not None
    if wants_profile and user.role != Role.patient:
        raise AppError(
            400,
            "profile_not_applicable",
            "Le profil patient ne s'applique qu'aux comptes patients.",
        )
    changed: list[str] = []
    for name in ("full_name", "phone", "preferred_language"):
        if name in fields:
            setattr(user, name, getattr(payload, name))
            changed.append(name)
    if wants_profile and payload.patient_profile is not None:
        changed += _apply_patient_profile(user, payload.patient_profile)
    if changed:
        audit.record(
            db,
            action=AuditAction.USER_UPDATE,
            actor=user,
            resource_type="user",
            resource_id=user.id,
            details={"fields": sorted(changed)},  # names only, never the values
            ip_address=ip_address,
        )
        db.commit()
    return UserOut.model_validate(user)


# ---- password ---------------------------------------------------------------------------------


def change_password(
    db: Session, user: User, payload: PasswordChangeIn, *, ip_address: str | None
) -> None:
    """New bcrypt hash + ``token_version`` bump: every token issued before stops working."""
    _verify_reauthentication(
        db,
        user,
        payload.current_password,
        action=AuditAction.USER_PASSWORD_CHANGE,
        ip_address=ip_address,
    )
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    audit.record(
        db,
        action=AuditAction.USER_PASSWORD_CHANGE,
        actor=user,
        resource_type="user",
        resource_id=user.id,
        ip_address=ip_address,
    )
    db.commit()


# ---- account deletion -------------------------------------------------------------------------


def delete_account(
    db: Session, user: User, payload: AccountDeleteIn, *, ip_address: str | None
) -> None:
    """Delete the account and, through the database cascades, every row it owns.

    For patients this removes documents, consultations, care plans, appointments, reminders,
    preparations and grants; the encrypted files are removed from the storage once the
    deletion is committed. AI interaction logs are kept for aggregate statistics but stripped
    of their link to the user and of their output. The audit entry is written first: its
    ``actor_id`` / ``patient_id`` become NULL with the deletion, ``resource_id`` keeps the id.
    """
    _verify_reauthentication(
        db, user, payload.password, action=AuditAction.USER_DELETE, ip_address=ip_address
    )
    stored_files = list(
        db.scalars(
            select(MedicalDocument.stored_filename).where(MedicalDocument.patient_id == user.id)
        )
    )
    audit.record(
        db,
        action=AuditAction.USER_DELETE,
        actor=user,
        resource_type="user",
        resource_id=user.id,
        details={"role": user.role.value, "documents_deleted": len(stored_files)},
        ip_address=ip_address,
    )
    db.flush()
    db.execute(
        update(AIInteraction)
        .where(AIInteraction.user_id == user.id)
        .values(user_id=None, output=None, input_sha256=None)
    )
    db.delete(user)
    db.commit()
    for stored_filename in stored_files:
        try:
            storage.delete_file(stored_filename)
        except (AppError, OSError):
            logger.warning("Stored file of a deleted account could not be removed")


# ---- access log -------------------------------------------------------------------------------


def my_audit_page(db: Session, user: User, *, limit: int, offset: int) -> Page[AuditLogOut]:
    """Events about my data (``patient_id = me``) or performed by me, newest first."""
    stmt = select(AuditLog).where(or_(AuditLog.patient_id == user.id, AuditLog.actor_id == user.id))
    return audit_page(db, stmt, limit=limit, offset=offset)
