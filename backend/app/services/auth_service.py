"""Registration, login (with throttling) and logout."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import create_access_token, dummy_verify, hash_password, verify_password
from app.core.time import utcnow
from app.models.directory import Specialty
from app.models.enums import AuditOutcome, DoctorVerification, Role
from app.models.user import DoctorProfile, PatientProfile, User
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut
from app.services import audit
from app.services.audit import AuditAction
from app.services.rate_limit import get_login_limiter, too_many_attempts_error
from app.services.user_service import validation_error


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalars(select(User).where(func.lower(User.email) == email.strip().lower())).first()


def require_active_specialty(
    db: Session, code: str | None, *, field: str = "specialty_code"
) -> str:
    """The specialty must exist (and be active) in the ``specialties`` table."""
    found = (
        db.scalar(
            select(Specialty.code).where(Specialty.code == code, Specialty.is_active.is_(True))
        )
        if code
        else None
    )
    if found is None:
        raise validation_error(field, "Spécialité inconnue ou inactive.")
    return found


def issue_token(user: User) -> TokenOut:
    token, expires_in = create_access_token(user.id, user.role.value, user.token_version)
    return TokenOut(access_token=token, expires_in=expires_in, user=UserOut.model_validate(user))


def _email_taken() -> AppError:
    return AppError(
        409, "email_already_registered", "Un compte existe déjà avec cette adresse e-mail."
    )


def _invalid_credentials() -> AppError:
    return AppError(401, "invalid_credentials", "E-mail ou mot de passe incorrect.")


def register(db: Session, payload: RegisterIn, *, ip_address: str | None) -> TokenOut:
    """Self-registration (patient, doctor, caregiver — never admin). Doctors start ``pending``."""
    if find_user_by_email(db, payload.email) is not None:
        raise _email_taken()
    role = Role(payload.role)
    if role == Role.doctor:
        require_active_specialty(db, payload.specialty_code)
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=role,
        full_name=payload.full_name,
        phone=payload.phone,
        preferred_language=payload.preferred_language,
        is_active=True,
        token_version=0,
        last_login_at=utcnow(),  # registration signs the user in
    )
    if role == Role.patient:
        user.patient_profile = PatientProfile(accessibility_needs=[])
    elif role == Role.doctor:
        user.doctor_profile = DoctorProfile(
            specialty_code=payload.specialty_code,
            license_number=payload.license_number or None,
            verification_status=DoctorVerification.pending,
        )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:  # concurrent registration with the same e-mail
        db.rollback()
        raise _email_taken() from exc
    audit.record(
        db,
        action=AuditAction.AUTH_REGISTER,
        actor=user,
        resource_type="user",
        resource_id=user.id,
        details={"role": role.value},
        ip_address=ip_address,
    )
    db.commit()
    return issue_token(user)


def _record_login_failure(
    db: Session, user: User | None, reason: str, ip_address: str | None
) -> None:
    # Never the password nor the submitted e-mail: the reason (and the account, if it exists).
    audit.record(
        db,
        action=AuditAction.AUTH_LOGIN_FAILED,
        actor=user,
        outcome=AuditOutcome.denied,
        resource_type="user" if user else None,
        resource_id=user.id if user else None,
        details={"reason": reason},
        ip_address=ip_address,
        commit=True,
    )


def login(db: Session, payload: LoginIn, *, ip_address: str | None) -> TokenOut:
    """Unknown e-mail and wrong password give the same 401 (and comparable timing).

    The disabled-account 403 is only revealed after a correct password.
    """
    limiter = get_login_limiter()
    email = payload.email
    retry_after = limiter.retry_after(email, ip_address)
    if retry_after is not None:
        _record_login_failure(db, find_user_by_email(db, email), "too_many_attempts", ip_address)
        raise too_many_attempts_error(retry_after)

    user = find_user_by_email(db, email)
    if user is None:
        dummy_verify(payload.password)
        limiter.register_failure(email, ip_address)
        _record_login_failure(db, None, "unknown_email", ip_address)
        raise _invalid_credentials()
    if not verify_password(payload.password, user.password_hash):
        limiter.register_failure(email, ip_address)
        _record_login_failure(db, user, "bad_password", ip_address)
        raise _invalid_credentials()
    if not user.is_active:
        _record_login_failure(db, user, "account_disabled", ip_address)
        raise AppError(403, "account_disabled", "Ce compte est désactivé.")

    limiter.register_success(email)
    user.last_login_at = utcnow()
    audit.record(
        db,
        action=AuditAction.AUTH_LOGIN,
        actor=user,
        resource_type="user",
        resource_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    return issue_token(user)


def logout(db: Session, user: User, *, ip_address: str | None) -> None:
    """Server-side logout: bumping ``token_version`` revokes every token issued so far.

    A token copied before logout (shared device, browser extension, proxy log) must not keep
    working until it expires. Logging out therefore ends the user's sessions on every device,
    exactly like a password change or a deactivation.
    """
    user.token_version += 1
    audit.record(
        db,
        action=AuditAction.AUTH_LOGOUT,
        actor=user,
        resource_type="user",
        resource_id=user.id,
        ip_address=ip_address,
        commit=True,
    )
