"""Consent-based sharing: grants managed by the patient (API §8) and grantee views (API §9).

Grant rules (active grant, listed documents, ``can_download``, ``share_followup``,
``can_add_careplan``, verified doctors) are evaluated ONLY by ``app.services.access``; this module
validates what a patient may put in a grant and builds what a grantee may see:

* grantees never receive the patient's raw preparation inputs, the AI draft or its validation
  notes — only the patient-validated ``content`` of preparations marked ``ready``;
* the patient profile shared is limited to name, birth year, governorate and city;
* audit ``details`` hold ids, counts, flags and reasons only — never medical content.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.taxonomy import SPECIALTIES, normalize_text
from app.core.time import utcnow
from app.models.enums import DoctorVerification, GrantStatus, PreparationStatus, Role
from app.models.records import CarePlan, ConsultationPreparation, MedicalDocument
from app.models.sharing import AccessPermission
from app.models.system import AuditLog
from app.models.user import DoctorProfile, User
from app.schemas.care import (
    AppointmentOut,
    CarePlanCreate,
    CarePlanOut,
    ConsultationOut,
    FollowUpOut,
)
from app.schemas.preparations import PreparationInputs, PreparationOut
from app.schemas.sharing import (
    DoctorSearchItem,
    GrantCreate,
    GrantOut,
    GrantPreparationRef,
    GrantUpdate,
    SharedPatientDetail,
    SharedPatientSummary,
)
from app.services import access, audit, care_service, storage
from app.services.audit import AuditAction

DOCTOR_SEARCH_LIMIT = 20
ACCESS_HISTORY_LIMIT = 200
# attempted_action values for refusals on grantee endpoints that do not target one resource
ACTION_SHARED_PATIENT_LIST = "shared.patient.list"
ACTION_ACCESS_HISTORY = "shared.access_history.view"


# --------------------------------------------------------------------------------------------
# Patient side: doctor search
# --------------------------------------------------------------------------------------------


def search_doctors(db: Session, query: str) -> list[DoctorSearchItem]:
    """Verified, active doctors whose name or specialty matches ``query`` (accent-insensitive).

    Matching is done in Python on the (small) list of verified doctors so that accents and case
    are handled the same way on SQLite and PostgreSQL.
    """
    needle = normalize_text(query)
    if len(needle) < 2:
        return []
    specialty_codes = {
        spec.code
        for spec in SPECIALTIES
        if any(needle in normalize_text(term) for term in spec.all_terms() if term)
    }
    doctors = db.scalars(
        select(User)
        .join(DoctorProfile, DoctorProfile.user_id == User.id)
        .where(
            User.role == Role.doctor,
            User.is_active.is_(True),
            DoctorProfile.verification_status == DoctorVerification.verified,
        )
        .order_by(User.full_name, User.id)
    )
    items: list[DoctorSearchItem] = []
    for doctor in doctors:
        profile = doctor.doctor_profile
        if profile is None:
            continue
        if needle in normalize_text(doctor.full_name) or profile.specialty_code in specialty_codes:
            items.append(
                DoctorSearchItem(
                    id=doctor.id,
                    full_name=doctor.full_name,
                    specialty_code=profile.specialty_code,
                    specialty_name=profile.specialty_name,
                    practice_center_name=profile.practice_center_name,
                )
            )
        if len(items) >= DOCTOR_SEARCH_LIMIT:
            break
    return items


# --------------------------------------------------------------------------------------------
# Patient side: grants
# --------------------------------------------------------------------------------------------


def _field_error(status: int, code: str, field: str, message: str) -> AppError:
    return AppError(status, code, message, details=[{"field": field, "message": message}])


def _check_expiry(expires_at: datetime | None) -> None:
    if expires_at is not None and expires_at <= utcnow():
        raise _field_error(
            422, "validation_error", "expires_at", "La date d'expiration doit être dans le futur."
        )


def _check_careplan_flag(grantee: User, can_add_careplan: bool) -> None:
    if can_add_careplan and grantee.role != Role.doctor:
        raise _field_error(
            422,
            "careplan_permission_doctor_only",
            "can_add_careplan",
            "Seul un médecin peut être autorisé à ajouter des consignes de suivi.",
        )


def _resolve_grantee(
    db: Session, patient: User, grantee_id: int | None, grantee_email: str | None
) -> User:
    """Same 404 whether the person does not exist or is not eligible (no account probing)."""
    if grantee_id is not None:
        grantee = db.get(User, grantee_id)
    else:
        email = (grantee_email or "").strip().lower()
        grantee = db.scalars(select(User).where(func.lower(User.email) == email)).first()
    if grantee is None or grantee.id == patient.id or not access.is_eligible_grantee(grantee):
        raise AppError(
            404,
            "grantee_not_found",
            "Aucun médecin vérifié ni aidant ne correspond à cette personne.",
        )
    return grantee


def _owned_documents(db: Session, patient_id: int, ids: list[int]) -> list[MedicalDocument]:
    if not ids:
        return []
    found = {
        d.id: d
        for d in db.scalars(
            select(MedicalDocument).where(
                MedicalDocument.patient_id == patient_id, MedicalDocument.id.in_(ids)
            )
        )
    }
    if len(found) != len(set(ids)):
        raise AppError(404, "document_not_found", "Document introuvable.")
    return [found[i] for i in ids]


def _owned_ready_preparations(
    db: Session, patient_id: int, ids: list[int]
) -> list[ConsultationPreparation]:
    if not ids:
        return []
    found = {
        p.id: p
        for p in db.scalars(
            select(ConsultationPreparation).where(
                ConsultationPreparation.patient_id == patient_id,
                ConsultationPreparation.id.in_(ids),
            )
        )
    }
    if len(found) != len(set(ids)):
        raise AppError(404, "preparation_not_found", "Préparation introuvable.")
    if any(p.status != PreparationStatus.ready for p in found.values()):
        raise AppError(
            409,
            "preparation_not_ready",
            "Seules les préparations finalisées (statut « prête ») peuvent être partagées.",
        )
    return [found[i] for i in ids]


def _check_not_empty(
    documents: list[MedicalDocument],
    preparations: list[ConsultationPreparation],
    share_followup: bool,
) -> None:
    if not (documents or preparations or share_followup):
        raise _field_error(
            422,
            "validation_error",
            "document_ids",
            "Sélectionnez au moins un élément à partager (ou révoquez l'accès).",
        )


def _audit_details(grant: AccessPermission) -> dict[str, object]:
    return {
        "grantee_role": grant.grantee.role.value,
        "document_count": len(grant.documents),
        "preparation_count": len(grant.preparations),
        "share_followup": grant.share_followup,
        "can_download": grant.can_download,
        "can_add_careplan": grant.can_add_careplan,
        "has_expiry": grant.expires_at is not None,
    }


def list_grants(
    db: Session, patient: User, status: GrantStatus | None = None
) -> list[AccessPermission]:
    grants = db.scalars(
        select(AccessPermission)
        .where(AccessPermission.patient_id == patient.id)
        .order_by(AccessPermission.created_at.desc(), AccessPermission.id.desc())
    )
    now = utcnow()
    return [g for g in grants if status is None or g.status_at(now) == status]


def get_grant(db: Session, patient: User, grant_id: int) -> AccessPermission:
    grant = db.get(AccessPermission, grant_id)
    if grant is None or grant.patient_id != patient.id:
        raise AppError(404, "grant_not_found", "Autorisation de partage introuvable.")
    return grant


def _grant_not_active() -> AppError:
    return AppError(
        409, "grant_not_active", "Cette autorisation n'est plus active (expirée ou révoquée)."
    )


def create_grant(
    db: Session, patient: User, data: GrantCreate, *, ip_address: str | None = None
) -> AccessPermission:
    _check_expiry(data.expires_at)
    grantee = _resolve_grantee(db, patient, data.grantee_id, data.grantee_email)
    _check_careplan_flag(grantee, data.can_add_careplan)
    documents = _owned_documents(db, patient.id, data.document_ids)
    preparations = _owned_ready_preparations(db, patient.id, data.preparation_ids)
    if access.get_active_grant(db, patient_id=patient.id, grantee_id=grantee.id) is not None:
        raise AppError(
            409,
            "grant_already_active",
            "Un accès actif existe déjà pour cette personne : modifiez-le ou révoquez-le.",
        )
    grant = AccessPermission(
        patient=patient,
        grantee=grantee,
        purpose=data.purpose or None,
        share_followup=data.share_followup,
        can_download=data.can_download,
        can_add_careplan=data.can_add_careplan,
        expires_at=data.expires_at,
    )
    grant.documents = documents
    grant.preparations = preparations
    db.add(grant)
    db.flush()
    audit.record(
        db,
        action=AuditAction.GRANT_CREATE,
        actor=patient,
        resource_type="grant",
        resource_id=grant.id,
        patient_id=patient.id,
        details=_audit_details(grant),
        ip_address=ip_address,
    )
    db.commit()
    return grant


def update_grant(
    db: Session, patient: User, grant_id: int, data: GrantUpdate, *, ip_address: str | None = None
) -> AccessPermission:
    grant = get_grant(db, patient, grant_id)
    if not grant.is_active:
        raise _grant_not_active()
    fields = data.model_fields_set
    if "expires_at" in fields:
        _check_expiry(data.expires_at)
    can_add_careplan = (
        grant.can_add_careplan if data.can_add_careplan is None else data.can_add_careplan
    )
    _check_careplan_flag(grant.grantee, can_add_careplan)
    documents = (
        grant.documents
        if data.document_ids is None
        else _owned_documents(db, patient.id, data.document_ids)
    )
    preparations = (
        grant.preparations
        if data.preparation_ids is None
        else _owned_ready_preparations(db, patient.id, data.preparation_ids)
    )
    share_followup = grant.share_followup if data.share_followup is None else data.share_followup
    _check_not_empty(documents, preparations, share_followup)

    grant.documents = list(documents)
    grant.preparations = list(preparations)
    grant.share_followup = share_followup
    grant.can_add_careplan = can_add_careplan
    if data.can_download is not None:
        grant.can_download = data.can_download
    if "expires_at" in fields:
        grant.expires_at = data.expires_at
    if "purpose" in fields:
        grant.purpose = data.purpose or None
    audit.record(
        db,
        action=AuditAction.GRANT_UPDATE,
        actor=patient,
        resource_type="grant",
        resource_id=grant.id,
        patient_id=patient.id,
        details=_audit_details(grant),
        ip_address=ip_address,
    )
    db.commit()
    return grant


def revoke_grant(
    db: Session, patient: User, grant_id: int, *, ip_address: str | None = None
) -> AccessPermission:
    """Effective on the grantee's next request: access checks run on every request."""
    grant = get_grant(db, patient, grant_id)
    if not grant.is_active:
        raise _grant_not_active()
    grant.revoked_at = utcnow()
    audit.record(
        db,
        action=AuditAction.GRANT_REVOKE,
        actor=patient,
        resource_type="grant",
        resource_id=grant.id,
        patient_id=patient.id,
        details={"grantee_role": grant.grantee.role.value},
        ip_address=ip_address,
    )
    db.commit()
    return grant


# --------------------------------------------------------------------------------------------
# Grantee side (doctor / caregiver)
# --------------------------------------------------------------------------------------------


def ensure_grantee(db: Session, user: User, *, action: str, ip_address: str | None) -> User:
    """Gate run first on every /shared endpoint (including lists that target no patient).

    Uses the rules of ``access`` (GRANTEE_ROLES, is_eligible_grantee) and audits refusals, so an
    unverified doctor is refused with 403 ``doctor_not_verified`` everywhere.
    """
    if user.role not in access.GRANTEE_ROLES:
        audit.record_denied(
            db,
            actor=user,
            reason="role_not_grantee",
            attempted_action=action,
            ip_address=ip_address,
        )
        raise AppError(
            403, "forbidden_role", "Cette action est réservée aux médecins et aux aidants."
        )
    if not access.is_eligible_grantee(user):
        audit.record_denied(
            db,
            actor=user,
            reason="grantee_not_eligible",
            attempted_action=action,
            ip_address=ip_address,
        )
        raise AppError(
            403,
            "doctor_not_verified",
            "Votre compte médecin doit être vérifié par un administrateur.",
        )
    return user


def _ready(preparations: Iterable[ConsultationPreparation]) -> list[ConsultationPreparation]:
    return [p for p in preparations if p.status == PreparationStatus.ready]


def grant_for_grantee(grant: AccessPermission) -> GrantOut:
    """GrantOut as seen by the grantee: preparations reverted to draft are not listed."""
    out = GrantOut.model_validate(grant)
    ready = [GrantPreparationRef(id=p.id, title=p.title) for p in _ready(grant.preparations)]
    return out.model_copy(update={"preparations": ready})


def shared_preparation_out(prep: ConsultationPreparation) -> PreparationOut:
    """Only the patient-validated content: no raw inputs, no AI draft, no validation notes."""
    return PreparationOut(
        id=prep.id,
        patient_id=prep.patient_id,
        title=prep.title,
        appointment_id=prep.appointment_id,
        status=prep.status,
        inputs=PreparationInputs(),
        ai_draft=None,
        content=prep.content,
        ai=prep.ai_meta,
        validation=None,
        generated_at=prep.generated_at,
        created_at=prep.created_at,
        updated_at=prep.updated_at,
    )


def list_shared_patients(db: Session, grantee: User) -> list[SharedPatientSummary]:
    summaries: list[SharedPatientSummary] = []
    seen: set[int] = set()
    for grant in db.scalars(access.active_grants_query(grantee_id=grantee.id)):
        if grant.patient_id in seen:  # defensive: at most one active grant per pair
            continue
        seen.add(grant.patient_id)
        profile = grant.patient.patient_profile
        summaries.append(
            SharedPatientSummary(
                patient_id=grant.patient_id,
                full_name=grant.patient.full_name,
                birth_year=profile.birth_year if profile else None,
                grant=grant_for_grantee(grant),
                document_count=len(grant.documents),
                preparation_count=len(_ready(grant.preparations)),
            )
        )
    return summaries


def shared_patient_detail(
    db: Session, grantee: User, patient_id: int, *, ip_address: str | None
) -> SharedPatientDetail:
    grant = access.require_grant(
        db, grantee, patient_id, action=AuditAction.SHARED_PATIENT_VIEW, ip_address=ip_address
    )
    profile = grant.patient.patient_profile
    return SharedPatientDetail(
        patient_id=grant.patient_id,
        full_name=grant.patient.full_name,
        birth_year=profile.birth_year if profile else None,
        governorate=profile.governorate if profile else None,
        city=profile.city if profile else None,
        grant=grant_for_grantee(grant),
    )


def _grant_for_section(
    db: Session, grantee: User, patient_id: int, section: str, ip_address: str | None
) -> AccessPermission:
    grant = access.require_grant(
        db,
        grantee,
        patient_id,
        action=AuditAction.SHARED_PATIENT_VIEW,
        ip_address=ip_address,
        record_success=False,
    )
    audit.record(
        db,
        action=AuditAction.SHARED_PATIENT_VIEW,
        actor=grantee,
        resource_type="patient",
        resource_id=patient_id,
        patient_id=patient_id,
        details={"grant_id": grant.id, "section": section},
        ip_address=ip_address,
        commit=True,
    )
    return grant


def shared_documents(
    db: Session, grantee: User, patient_id: int, *, ip_address: str | None
) -> list[MedicalDocument]:
    grant = _grant_for_section(db, grantee, patient_id, "documents", ip_address)
    return sorted(grant.documents, key=lambda d: (d.created_at, d.id), reverse=True)


def shared_document(
    db: Session, grantee: User, document_id: int, *, ip_address: str | None
) -> MedicalDocument:
    document, _ = access.require_document_access(db, grantee, document_id, ip_address=ip_address)
    return document


def shared_document_file(
    db: Session, grantee: User, document_id: int, *, ip_address: str | None
) -> tuple[MedicalDocument, bytes]:
    document, _ = access.require_document_access(
        db, grantee, document_id, download=True, ip_address=ip_address
    )
    return document, storage.read_file(document.stored_filename)


def shared_preparations(
    db: Session, grantee: User, patient_id: int, *, ip_address: str | None
) -> list[PreparationOut]:
    grant = _grant_for_section(db, grantee, patient_id, "preparations", ip_address)
    return [shared_preparation_out(p) for p in _ready(grant.preparations)]


def shared_preparation(
    db: Session, grantee: User, preparation_id: int, *, ip_address: str | None
) -> PreparationOut:
    prep, _ = access.require_preparation_access(db, grantee, preparation_id, ip_address=ip_address)
    return shared_preparation_out(prep)


def shared_followup(
    db: Session, grantee: User, patient_id: int, *, ip_address: str | None
) -> FollowUpOut:
    access.require_followup_access(db, grantee, patient_id, ip_address=ip_address)
    return FollowUpOut(
        consultations=[
            ConsultationOut.model_validate(c)
            for c in care_service.list_consultations(db, patient_id)
        ],
        care_plans=[
            CarePlanOut.model_validate(p) for p in care_service.list_care_plans(db, patient_id)
        ],
        appointments=[
            AppointmentOut.model_validate(a) for a in care_service.list_appointments(db, patient_id)
        ],
    )


def add_care_plan(
    db: Session, doctor: User, patient_id: int, data: CarePlanCreate, *, ip_address: str | None
) -> CarePlan:
    """A follow-up instruction written by a doctor whose active grant has ``can_add_careplan``."""
    grant = access.require_careplan_write(db, doctor, patient_id, ip_address=ip_address)
    if data.consultation_id is not None and not grant.share_followup:
        # The doctor cannot see this patient's consultations: do not confirm that an id exists.
        raise AppError(404, "consultation_not_found", "Consultation introuvable.")
    plan = care_service.new_care_plan(db, patient_id=patient_id, author=doctor, data=data)
    db.flush()
    audit.record(
        db,
        action=AuditAction.SHARED_CAREPLAN_CREATE,
        actor=doctor,
        resource_type="care_plan",
        resource_id=plan.id,
        patient_id=patient_id,
        details={"grant_id": grant.id},
        ip_address=ip_address,
    )
    db.commit()
    return plan


def access_history(db: Session, grantee: User) -> list[AuditLog]:
    return list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.actor_id == grantee.id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(ACCESS_HISTORY_LIMIT)
        )
    )
