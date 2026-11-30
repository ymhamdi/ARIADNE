"""Administration: statistics, accounts, doctor verification, directory management, audit log.

Data minimisation: admins never receive medical content (document text, summaries,
preparations) and account views omit the patient profile (birth year, place, accessibility needs).
"""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import TUNIS_TZ, ensure_utc, today_tunis, utcnow
from app.models.directory import HealthcareCenter, HealthcareService
from app.models.enums import (
    AIKind,
    AIStatus,
    AuditOutcome,
    CenterVerification,
    DoctorVerification,
    Role,
)
from app.models.records import MedicalDocument
from app.models.system import AIInteraction, AuditLog
from app.models.user import DoctorProfile, User
from app.schemas.admin import (
    AdminStats,
    AIKindStats,
    AuditDay,
    AuditLogOut,
    DoctorVerificationIn,
    UserActiveIn,
)
from app.schemas.auth import UserOut
from app.schemas.common import Page
from app.schemas.directory import (
    CenterCreate,
    CenterOut,
    CenterUpdate,
    CenterVerificationIn,
    ServiceBase,
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
)
from app.services import audit
from app.services.access import active_grants_query
from app.services.audit import AuditAction
from app.services.auth_service import require_active_specialty
from app.services.directory_service import DirectoryFilters, center_to_out, get_center, list_centers
from app.services.user_service import audit_page, paginate

AUDIT_DAYS = 7


def _count(db: Session, stmt: Any) -> int:
    return db.scalar(select(func.count()).select_from(stmt.subquery())) or 0


# ---- statistics -------------------------------------------------------------------------------


def _ai_stats(db: Session) -> list[AIKindStats]:
    """Per kind: successful vs failed calls; average latency of the successful ones."""
    is_ok = AIInteraction.status == AIStatus.ok
    rows = db.execute(
        select(
            AIInteraction.kind,
            func.count(),
            func.sum(case((is_ok, 1), else_=0)),
            func.avg(case((is_ok, AIInteraction.latency_ms), else_=None)),
        ).group_by(AIInteraction.kind)
    ).all()
    by_kind = {AIKind(kind): (total, ok or 0, avg) for kind, total, ok, avg in rows}
    stats = []
    for kind in AIKind:
        total, ok, avg = by_kind.get(kind, (0, 0, None))
        stats.append(
            AIKindStats(
                kind=kind,
                ok=ok,
                failed=total - ok,
                avg_latency_ms=round(float(avg), 1) if avg is not None else None,
            )
        )
    return stats


def _audit_days(db: Session) -> list[AuditDay]:
    """Events per calendar day in Tunisia (UTC+1) over the last 7 days, oldest first."""
    today = today_tunis()
    days = [today - timedelta(days=n) for n in range(AUDIT_DAYS - 1, -1, -1)]
    start = datetime.combine(days[0], time.min, tzinfo=TUNIS_TZ).astimezone(UTC)
    counts = {day: [0, 0] for day in days}
    rows = db.execute(
        select(AuditLog.created_at, AuditLog.outcome).where(AuditLog.created_at >= start)
    )
    for created_at, outcome in rows:
        bucket = counts.get(ensure_utc(created_at).astimezone(TUNIS_TZ).date())
        if bucket is not None:
            bucket[0] += 1
            bucket[1] += outcome == AuditOutcome.denied
    return [
        AuditDay(date=day, total=total, denied=denied) for day, (total, denied) in counts.items()
    ]


def compute_stats(db: Session) -> AdminStats:
    """Counts only. Centres and services: active rows (a deleted centre is deactivated)."""
    users_by_role = {role.value: 0 for role in Role}
    for role, count in db.execute(select(User.role, func.count()).group_by(User.role)):
        users_by_role[Role(role).value] = count

    centers_by_verification = {status.value: 0 for status in CenterVerification}
    rows = db.execute(
        select(HealthcareCenter.verification_status, func.count())
        .where(HealthcareCenter.is_active.is_(True))
        .group_by(HealthcareCenter.verification_status)
    )
    for status, count in rows:
        centers_by_verification[CenterVerification(status).value] = count

    return AdminStats(
        users_by_role=users_by_role,
        doctors_pending_verification=_count(
            db,
            select(DoctorProfile.user_id).where(
                DoctorProfile.verification_status == DoctorVerification.pending
            ),
        ),
        centers_total=sum(centers_by_verification.values()),
        centers_by_verification=centers_by_verification,
        services_total=_count(
            db,
            select(HealthcareService.id)
            .join(HealthcareCenter, HealthcareService.center_id == HealthcareCenter.id)
            .where(HealthcareService.is_active.is_(True), HealthcareCenter.is_active.is_(True)),
        ),
        documents_total=_count(db, select(MedicalDocument.id)),
        active_grants=_count(db, active_grants_query().order_by(None)),
        ai_by_kind=_ai_stats(db),
        audit_last_7_days=_audit_days(db),
        generated_at=utcnow(),
    )


# ---- accounts ---------------------------------------------------------------------------------


def admin_user_out(user: User) -> UserOut:
    """Account data only: the patient profile is withheld from administrators."""
    return UserOut.model_validate(user).model_copy(update={"patient_profile": None})


def list_users(
    db: Session,
    *,
    role: Role | None,
    q: str | None,
    is_active: bool | None,
    limit: int,
    offset: int,
) -> Page[UserOut]:
    stmt = select(User)
    if role is not None:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    if q and q.strip():
        pattern = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(func.lower(User.full_name).like(pattern), func.lower(User.email).like(pattern))
        )
    rows, total = paginate(
        db, stmt.order_by(User.created_at.desc(), User.id.desc()), limit=limit, offset=offset
    )
    return Page[UserOut](
        items=[admin_user_out(u) for u in rows], total=total, limit=limit, offset=offset
    )


def _get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "user_not_found", "Utilisateur introuvable.")
    return user


def set_user_active(
    db: Session, admin: User, user_id: int, payload: UserActiveIn, *, ip_address: str | None
) -> UserOut:
    """Deactivation also bumps ``token_version``: the user's tokens stop working at once."""
    if user_id == admin.id:
        raise AppError(
            400,
            "cannot_modify_self",
            "Vous ne pouvez pas modifier votre propre compte depuis l'administration.",
        )
    user = _get_user(db, user_id)
    previous = user.is_active
    if previous != payload.is_active:
        user.is_active = payload.is_active
        if not payload.is_active:
            user.token_version += 1
    audit.record(
        db,
        action=AuditAction.ADMIN_USER_UPDATE,
        actor=admin,
        resource_type="user",
        resource_id=user.id,
        patient_id=user.id if user.role == Role.patient else None,
        details={"is_active": payload.is_active, "previous_is_active": previous},
        ip_address=ip_address,
    )
    db.commit()
    return admin_user_out(user)


def set_doctor_verification(
    db: Session,
    admin: User,
    user_id: int,
    payload: DoctorVerificationIn,
    *,
    ip_address: str | None,
) -> UserOut:
    """Only verified doctors can receive grants (``services.access.is_eligible_grantee``)."""
    user = db.get(User, user_id)
    if user is None or user.role != Role.doctor:
        raise AppError(404, "doctor_not_found", "Médecin introuvable.")
    profile = user.doctor_profile
    if profile is None:
        profile = DoctorProfile()
        user.doctor_profile = profile
    previous = profile.verification_status
    status = DoctorVerification(payload.status)
    profile.verification_status = status
    profile.verification_note = payload.note or None
    verified = status == DoctorVerification.verified
    profile.verified_at = utcnow() if verified else None
    profile.verified_by_id = admin.id if verified else None
    audit.record(
        db,
        action=AuditAction.ADMIN_DOCTOR_VERIFICATION,
        actor=admin,
        resource_type="user",
        resource_id=user.id,
        details={
            "status": status.value,
            "previous_status": previous.value if previous else None,
        },
        ip_address=ip_address,
    )
    db.commit()
    return admin_user_out(user)


# ---- directory ----------------------------------------------------------------------------------


def list_centers_admin(
    db: Session, filters: DirectoryFilters, *, include_inactive: bool, limit: int, offset: int
) -> Page[CenterOut]:
    """Like the public directory, plus rejected centres, inactive services and (optionally)
    inactive centres."""
    filters.include_inactive = include_inactive
    filters.include_rejected = True
    items, total = list_centers(db, filters, limit=limit, offset=offset)
    return Page[CenterOut](
        items=[center_to_out(c, include_inactive_services=True) for c in items],
        total=total,
        limit=limit,
        offset=offset,
    )


def _stamp_center_verification(
    center: HealthcareCenter,
    admin: User,
    previous: CenterVerification | None,
    *,
    force: bool,
) -> None:
    """``verified_at`` / ``verified_by_id`` describe the current verification only."""
    if center.verification_status != CenterVerification.verified:
        center.verified_at = None
        center.verified_by_id = None
    elif force or previous != CenterVerification.verified or center.verified_at is None:
        center.verified_at = utcnow()
        center.verified_by_id = admin.id


def _center_fields(payload: CenterCreate) -> dict[str, Any]:
    data = payload.model_dump()
    data["languages"] = list(dict.fromkeys(data["languages"]))
    return data


def _center_out(db: Session, center: HealthcareCenter) -> CenterOut:
    db.refresh(center)
    return center_to_out(center, include_inactive_services=True)


def create_center(
    db: Session, admin: User, payload: CenterCreate, *, ip_address: str | None
) -> CenterOut:
    center = HealthcareCenter(**_center_fields(payload), is_active=True)
    _stamp_center_verification(center, admin, None, force=True)
    db.add(center)
    db.flush()
    audit.record(
        db,
        action=AuditAction.ADMIN_CENTER_CREATE,
        actor=admin,
        resource_type="center",
        resource_id=center.id,
        details={"verification_status": center.verification_status.value},
        ip_address=ip_address,
    )
    db.commit()
    return _center_out(db, center)


def update_center(
    db: Session, admin: User, center_id: int, payload: CenterUpdate, *, ip_address: str | None
) -> CenterOut:
    """Full replacement (PUT): every field of the payload is written."""
    center = get_center(db, center_id, include_inactive=True)
    previous = center.verification_status
    data = _center_fields(payload)
    changed = sorted(name for name, value in data.items() if getattr(center, name) != value)
    for name, value in data.items():
        setattr(center, name, value)
    _stamp_center_verification(center, admin, previous, force=False)
    audit.record(
        db,
        action=AuditAction.ADMIN_CENTER_UPDATE,
        actor=admin,
        resource_type="center",
        resource_id=center.id,
        details={"fields": changed},
        ip_address=ip_address,
    )
    db.commit()
    return _center_out(db, center)


def deactivate_center(db: Session, admin: User, center_id: int, *, ip_address: str | None) -> None:
    """Soft delete: the centre disappears from the directory but stays in the database."""
    center = get_center(db, center_id, include_inactive=True)
    center.is_active = False
    audit.record(
        db,
        action=AuditAction.ADMIN_CENTER_DEACTIVATE,
        actor=admin,
        resource_type="center",
        resource_id=center.id,
        ip_address=ip_address,
    )
    db.commit()


def set_center_verification(
    db: Session,
    admin: User,
    center_id: int,
    payload: CenterVerificationIn,
    *,
    ip_address: str | None,
) -> CenterOut:
    center = get_center(db, center_id, include_inactive=True)
    previous = center.verification_status
    center.verification_status = payload.verification_status
    center.verification_note = payload.note or None
    if payload.source is not None:
        center.source = payload.source
    if payload.source_url is not None:
        center.source_url = payload.source_url
    _stamp_center_verification(center, admin, previous, force=True)
    audit.record(
        db,
        action=AuditAction.ADMIN_CENTER_VERIFICATION,
        actor=admin,
        resource_type="center",
        resource_id=center.id,
        details={
            "status": payload.verification_status.value,
            "previous_status": previous.value,
        },
        ip_address=ip_address,
    )
    db.commit()
    return _center_out(db, center)


def _service_fields(payload: ServiceBase) -> dict[str, Any]:
    """``availability_verified`` → ``availability_verified_at`` = now (cleared when false)."""
    data = payload.model_dump(exclude={"availability_verified"})
    data["availability_verified_at"] = utcnow() if payload.availability_verified else None
    return data


def _get_service(db: Session, service_id: int) -> HealthcareService:
    service = db.get(HealthcareService, service_id)
    if service is None:
        raise AppError(404, "service_not_found", "Service introuvable.")
    return service


def _service_audit(
    db: Session,
    admin: User,
    action: str,
    service: HealthcareService,
    ip_address: str | None,
    **details: Any,
) -> None:
    audit.record(
        db,
        action=action,
        actor=admin,
        resource_type="service",
        resource_id=service.id,
        details={"center_id": service.center_id, **details},
        ip_address=ip_address,
    )


def create_service(
    db: Session, admin: User, center_id: int, payload: ServiceCreate, *, ip_address: str | None
) -> ServiceOut:
    center = get_center(db, center_id, include_inactive=True)
    require_active_specialty(db, payload.specialty_code)
    service = HealthcareService(center_id=center.id, is_active=True, **_service_fields(payload))
    db.add(service)
    db.flush()
    _service_audit(
        db,
        admin,
        AuditAction.ADMIN_SERVICE_CREATE,
        service,
        ip_address,
        availability_verified=payload.availability_verified,
    )
    db.commit()
    db.refresh(service)
    return ServiceOut.model_validate(service)


def update_service(
    db: Session, admin: User, service_id: int, payload: ServiceUpdate, *, ip_address: str | None
) -> ServiceOut:
    """Full replacement (PUT)."""
    service = _get_service(db, service_id)
    if payload.specialty_code != service.specialty_code:
        require_active_specialty(db, payload.specialty_code)
    for name, value in _service_fields(payload).items():
        setattr(service, name, value)
    _service_audit(
        db,
        admin,
        AuditAction.ADMIN_SERVICE_UPDATE,
        service,
        ip_address,
        availability_verified=payload.availability_verified,
        is_active=payload.is_active,
    )
    db.commit()
    db.refresh(service)
    return ServiceOut.model_validate(service)


def deactivate_service(
    db: Session, admin: User, service_id: int, *, ip_address: str | None
) -> None:
    service = _get_service(db, service_id)
    service.is_active = False
    _service_audit(db, admin, AuditAction.ADMIN_SERVICE_DEACTIVATE, service, ip_address)
    db.commit()


# ---- audit log ----------------------------------------------------------------------------------


def list_audit(
    db: Session,
    *,
    action: str | None,
    actor_id: int | None,
    patient_id: int | None,
    outcome: AuditOutcome | None,
    limit: int,
    offset: int,
) -> Page[AuditLogOut]:
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action.strip())
    if actor_id is not None:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if patient_id is not None:
        stmt = stmt.where(AuditLog.patient_id == patient_id)
    if outcome is not None:
        stmt = stmt.where(AuditLog.outcome == outcome)
    return audit_page(db, stmt, limit=limit, offset=offset)
