"""Service layer for `patient_core` longitudinal records, encounters, and timeline."""

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.organizations.schemas import CareTeamAssignmentCreate
from app.modules.patient_core.models import (
    Allergy,
    ClinicalCondition,
    ClinicalNote,
    Encounter,
    Observation,
    Patient,
    PatientIdentifier,
    PatientProfile,
    TimelineEvent,
)
from app.modules.patient_core.schemas import (
    AllergyCreate,
    AllergyDTO,
    ClinicalConditionCreate,
    ClinicalConditionDTO,
    ClinicalNoteCreate,
    ClinicalNoteDTO,
    ClinicalNoteUpdate,
    ConfirmedFactPromotionInput,
    EncounterCreate,
    EncounterDTO,
    ObservationCreate,
    ObservationDTO,
    PatientClaimRequest,
    PatientClaimResponseDTO,
    PatientCreateRequest,
    PatientCreateResponseDTO,
    PatientDTO,
    PatientIdentifierDTO,
    PatientMeResponseDTO,
    PatientProfileDTO,
    PatientProfileUpdate,
    PatientSummaryDTO,
    TimelineEventCreate,
    TimelineEventDTO,
    build_provenance,
)
from app.security.passwords import generate_opaque_token, hash_opaque_token
from app.security.policy import CLINICIAN_DEFAULT_CATEGORIES
from app.shared.enums import (
    ActorRole,
    AuditOutcome,
    DataCategory,
    ProvenanceSourceType,
    VerificationStatus,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext, PaginatedResponse
from app.shared.time import ensure_utc, utc_now

_CLAIM_CODE_TTL_DAYS = 30
_PROVISIONAL_CREATOR_ROLES = {
    ActorRole.CLINIC_STAFF,
    ActorRole.CLINICIAN,
    ActorRole.ADMIN,
}


class PatientCoreService:
    """Authoritative longitudinal patient record, encounters, and timeline projection."""

    def __init__(
        self,
        db: Session,
        *,
        audit_service: AuditServiceProtocol,
        event_bus: EventBusProtocol,
        org_service: OrganizationServiceProtocol | None = None,
    ) -> None:
        self._db = db
        self._audit = audit_service
        self._event_bus = event_bus
        self._org_service = org_service

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_patient_or_404(self, patient_id: UUID) -> Patient:
        stmt = (
            select(Patient)
            .options(selectinload(Patient.profile))
            .where(Patient.id == patient_id)
        )
        patient = self._db.execute(stmt).scalar_one_or_none()
        if patient is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Patient record not found.",
            )
        return patient

    def _record_audit(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        metadata_json: dict[str, Any] | None = None,
    ) -> None:
        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=actor.purpose,
                outcome=AuditOutcome.ALLOWED,
                request_id=actor.request_id,
                metadata_json=metadata_json,
            )
        )

    @staticmethod
    def _provenance_defaults(
        actor: ActorContext,
    ) -> tuple[ProvenanceSourceType, VerificationStatus]:
        if actor.active_role == ActorRole.CLINICIAN:
            return (
                ProvenanceSourceType.CLINICIAN_ENTRY,
                VerificationStatus.CLINICIAN_VERIFIED,
            )
        return (
            ProvenanceSourceType.PATIENT_INPUT,
            VerificationStatus.SELF_REPORTED,
        )

    @staticmethod
    def _to_allergy_dto(row: Allergy) -> AllergyDTO:
        return AllergyDTO(
            id=row.id,
            patient_id=row.patient_id,
            substance=row.substance,
            reaction=row.reaction,
            severity=row.severity,
            provenance=build_provenance(
                recorded_by_user_id=row.recorded_by_user_id,
                recorded_by_role=row.recorded_by_role,
                organization_id=row.organization_id,
                source_type=row.source_type,
                source_id=row.source_id,
                source_reference_json=row.source_reference_json,
                verification_status=row.verification_status,
                data_category=row.data_category,
                created_at=row.created_at,
                updated_at=row.updated_at,
                effective_at=row.effective_at,
            ),
        )

    @staticmethod
    def _to_condition_dto(row: ClinicalCondition) -> ClinicalConditionDTO:
        return ClinicalConditionDTO(
            id=row.id,
            patient_id=row.patient_id,
            label=row.label,
            icd_or_code=row.icd_or_code,
            clinical_status=row.clinical_status,
            onset_date=row.onset_date,
            linked_condition_case_id=row.linked_condition_case_id,
            provenance=build_provenance(
                recorded_by_user_id=row.recorded_by_user_id,
                recorded_by_role=row.recorded_by_role,
                organization_id=row.organization_id,
                source_type=row.source_type,
                source_id=row.source_id,
                source_reference_json=row.source_reference_json,
                verification_status=row.verification_status,
                data_category=row.data_category,
                created_at=row.created_at,
                updated_at=row.updated_at,
                effective_at=row.effective_at,
            ),
        )

    @staticmethod
    def _to_observation_dto(row: Observation) -> ObservationDTO:
        return ObservationDTO(
            id=row.id,
            patient_id=row.patient_id,
            code=row.code,
            label=row.label,
            value_numeric=row.value_numeric,
            value_text=row.value_text,
            unit=row.unit,
            effective_at=row.effective_at,
            condition_case_id=row.condition_case_id,
            provenance=build_provenance(
                recorded_by_user_id=row.recorded_by_user_id,
                recorded_by_role=row.recorded_by_role,
                organization_id=row.organization_id,
                source_type=row.source_type,
                source_id=row.source_id,
                source_reference_json=row.source_reference_json,
                verification_status=row.verification_status,
                data_category=row.data_category,
                created_at=row.created_at,
                updated_at=row.updated_at,
                effective_at=row.effective_at,
            ),
        )

    @staticmethod
    def _require_clinician(actor: ActorContext, message: str) -> None:
        if actor.active_role != ActorRole.CLINICIAN:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message=message,
            )

    def _emit_encounter_signed(self, note: ClinicalNote, *, actor: ActorContext) -> None:
        self._event_bus.publish(
            DomainEvent(
                event_name="EncounterSigned",
                producer_module="patient_core",
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=note.patient_id,
                correlation_id=actor.request_id,
                payload={
                    "encounter_id": str(note.encounter_id),
                    "note_id": str(note.id),
                    "clinician_user_id": str(actor.user_id),
                    "organization_id": (
                        str(actor.organization_id) if actor.organization_id else None
                    ),
                },
            )
        )

    # ------------------------------------------------------------------
    # PatientCoreServiceProtocol methods
    # ------------------------------------------------------------------

    def get_patient_owner_user_id(self, patient_id: UUID) -> UUID | None:
        stmt = select(Patient.user_id).where(Patient.id == patient_id)
        return self._db.execute(stmt).scalar_one_or_none()

    def patient_exists(self, patient_id: UUID) -> bool:
        stmt = select(Patient.id).where(Patient.id == patient_id)
        return self._db.execute(stmt).scalar_one_or_none() is not None

    def get_patient_initials(self, patient_id: UUID) -> str | None:
        stmt = select(PatientProfile).where(PatientProfile.patient_id == patient_id)
        profile = self._db.execute(stmt).scalar_one_or_none()
        if profile is None:
            return None
        first = profile.first_name.strip()
        last = profile.last_name.strip()
        if not first or not last:
            return None
        return f"{first[0].upper()}. {last[0].upper()}."

    def get_severe_allergy_substances(self, patient_id: UUID) -> list[str]:
        stmt = (
            select(Allergy.substance)
            .where(Allergy.patient_id == patient_id, Allergy.severity == "severe")
            .order_by(Allergy.created_at.asc())
        )
        return list(self._db.execute(stmt).scalars().all())

    # ------------------------------------------------------------------
    # Patient registration & claiming
    # ------------------------------------------------------------------

    def get_my_patient(self, *, actor: ActorContext) -> PatientMeResponseDTO:
        """Resolve the authenticated patient's own longitudinal `Patient` record."""
        if actor.active_role != ActorRole.PATIENT:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Active role must be patient to look up your own patient record.",
            )

        stmt = (
            select(Patient)
            .options(selectinload(Patient.profile))
            .where(Patient.user_id == actor.user_id)
        )
        patient = self._db.execute(stmt).scalar_one_or_none()
        if patient is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="No patient record is linked to this account yet.",
            )

        self._record_audit(
            actor,
            patient_id=patient.id,
            action="patient.me.read",
            resource_type="patient",
            resource_id=str(patient.id),
        )
        return PatientMeResponseDTO(
            patient=PatientDTO.model_validate(patient),
            profile=(
                PatientProfileDTO.model_validate(patient.profile)
                if patient.profile is not None
                else None
            ),
        )

    def create_patient(
        self,
        payload: PatientCreateRequest,
        *,
        actor: ActorContext,
    ) -> PatientCreateResponseDTO:
        settings = get_settings()
        claim_code: str | None = None
        claim_code_hash: str | None = None
        claim_code_expires_at: datetime | None = None

        if actor.active_role == ActorRole.PATIENT:
            existing = self._db.execute(
                select(Patient.id).where(Patient.user_id == actor.user_id)
            ).scalar_one_or_none()
            if existing is not None:
                raise WaselCareError(
                    status_code=409,
                    code=ErrorCode.DUPLICATE_RESOURCE,
                    message="Authenticated user already owns a patient profile.",
                )
            owner_user_id: UUID | None = actor.user_id
            profile_status = "active"
        elif actor.active_role in _PROVISIONAL_CREATOR_ROLES:
            owner_user_id = None
            profile_status = "provisional"
            claim_code = generate_opaque_token()
            claim_code_hash = hash_opaque_token(claim_code, settings.token_hash_pepper)
            claim_code_expires_at = utc_now() + timedelta(days=_CLAIM_CODE_TTL_DAYS)
        else:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Role is not permitted to register a patient record.",
            )

        if payload.initial_clinician_user_id is not None:
            if actor.organization_id is None:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="X-Organization-Id is required when assigning an initial clinician.",
                )
            if self._org_service is not None and not self._org_service.has_active_org_membership(
                payload.initial_clinician_user_id,
                actor.organization_id,
                ActorRole.CLINICIAN,
            ):
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message=(
                        "Target user must hold an active clinician membership in the organization."
                    ),
                )

        patient = Patient(
            user_id=owner_user_id,
            claim_code_hash=claim_code_hash,
            claim_code_expires_at=claim_code_expires_at,
            profile_status=profile_status,
            created_by_user_id=actor.user_id,
            created_by_org_id=actor.organization_id,
        )
        self._db.add(patient)
        self._db.flush()

        profile = PatientProfile(
            patient_id=patient.id,
            first_name=payload.first_name,
            last_name=payload.last_name,
            date_of_birth=payload.date_of_birth,
            sex_at_birth=payload.sex_at_birth,
            blood_type=payload.blood_type,
            preferred_language=payload.preferred_language,
            emergency_contact_name=payload.emergency_contact_name,
            emergency_contact_phone=payload.emergency_contact_phone,
        )
        self._db.add(profile)

        identifier_rows: list[PatientIdentifier] = []
        for ident in payload.identifiers:
            row = PatientIdentifier(
                patient_id=patient.id,
                system=ident.system,
                value=ident.value,
                issuer_org_id=ident.issuer_org_id or actor.organization_id,
            )
            self._db.add(row)
            identifier_rows.append(row)

        try:
            self._db.commit()
        except IntegrityError as exc:
            self._db.rollback()
            raise WaselCareError(
                status_code=409,
                code=ErrorCode.DUPLICATE_RESOURCE,
                message="Duplicate patient identifier or ownership conflict.",
            ) from exc

        self._db.refresh(patient)
        self._db.refresh(profile)
        for row in identifier_rows:
            self._db.refresh(row)

        if payload.initial_clinician_user_id is not None and actor.organization_id is not None:
            assign_fn = getattr(self._org_service, "assign_care_team_member", None)
            if callable(assign_fn):
                assign_fn(
                    patient.id,
                    CareTeamAssignmentCreate(
                        clinician_user_id=payload.initial_clinician_user_id,
                        organization_id=actor.organization_id,
                        relationship_role="primary_clinician",
                        allowed_categories=list(CLINICIAN_DEFAULT_CATEGORIES),
                    ),
                )

        self._record_audit(
            actor,
            patient_id=patient.id,
            action="patient.create",
            resource_type="patient",
            resource_id=str(patient.id),
            metadata_json={"profile_status": profile_status},
        )
        self._event_bus.publish(
            DomainEvent(
                event_name="PatientCreated",
                producer_module="patient_core",
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=patient.id,
                correlation_id=actor.request_id,
                payload={
                    "patient_id": str(patient.id),
                    "profile_status": profile_status,
                },
            )
        )

        return PatientCreateResponseDTO(
            patient=PatientDTO.model_validate(patient),
            profile=PatientProfileDTO.model_validate(profile),
            identifiers=[PatientIdentifierDTO.model_validate(r) for r in identifier_rows],
            claim_code=claim_code,
        )

    def claim_provisional_patient(
        self,
        payload: PatientClaimRequest,
        *,
        actor: ActorContext,
    ) -> PatientClaimResponseDTO:
        if actor.active_role != ActorRole.PATIENT:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Only patients can claim a provisional patient profile.",
            )

        existing = self._db.execute(
            select(Patient.id).where(Patient.user_id == actor.user_id)
        ).scalar_one_or_none()
        if existing is not None:
            raise WaselCareError(
                status_code=409,
                code=ErrorCode.DUPLICATE_RESOURCE,
                message="Authenticated user already owns a patient profile.",
            )

        settings = get_settings()
        code_hash = hash_opaque_token(payload.claim_code, settings.token_hash_pepper)
        stmt = (
            select(Patient)
            .options(selectinload(Patient.profile))
            .where(
                Patient.claim_code_hash == code_hash,
                Patient.profile_status == "provisional",
            )
        )
        patient = self._db.execute(stmt).scalar_one_or_none()
        if patient is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Invalid or already claimed provisional patient code.",
            )

        if (
            patient.claim_code_expires_at is not None
            and ensure_utc(patient.claim_code_expires_at) <= utc_now()
        ):
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message="Claim code has expired.",
            )

        if patient.profile is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Patient profile not found.",
            )

        patient.user_id = actor.user_id
        patient.profile_status = "active"
        patient.claim_code_hash = None
        patient.claim_code_expires_at = None
        self._db.commit()
        self._db.refresh(patient)
        self._db.refresh(patient.profile)

        self._record_audit(
            actor,
            patient_id=patient.id,
            action="patient.claim",
            resource_type="patient",
            resource_id=str(patient.id),
        )

        return PatientClaimResponseDTO(
            patient=PatientDTO.model_validate(patient),
            profile=PatientProfileDTO.model_validate(patient.profile),
        )

    # ------------------------------------------------------------------
    # Summary & Profile
    # ------------------------------------------------------------------

    def get_patient_summary(
        self,
        patient_id: UUID,
        allowed_categories: set[DataCategory],
    ) -> PatientSummaryDTO:
        patient = self._get_patient_or_404(patient_id)

        profile_dto: PatientProfileDTO | None = None
        identifier_dtos: list[PatientIdentifierDTO] = []
        if DataCategory.PROFILE in allowed_categories:
            if patient.profile is not None:
                profile_dto = PatientProfileDTO.model_validate(patient.profile)
            ident_rows = (
                self._db.execute(
                    select(PatientIdentifier)
                    .where(PatientIdentifier.patient_id == patient_id)
                    .order_by(PatientIdentifier.created_at.asc())
                )
                .scalars()
                .all()
            )
            identifier_dtos = [PatientIdentifierDTO.model_validate(r) for r in ident_rows]

        allergies: list[AllergyDTO] = []
        if DataCategory.ALLERGIES in allowed_categories:
            allergies = self.list_allergies(patient_id)

        conditions: list[ClinicalConditionDTO] = []
        if DataCategory.GENERAL_CONDITIONS in allowed_categories:
            conditions = self.list_conditions(patient_id)

        recent_observations: list[ObservationDTO] = []
        if DataCategory.OBSERVATIONS in allowed_categories:
            obs_rows = (
                self._db.execute(
                    select(Observation)
                    .where(Observation.patient_id == patient_id)
                    .order_by(Observation.effective_at.desc(), Observation.created_at.desc())
                    .limit(20)
                )
                .scalars()
                .all()
            )
            recent_observations = [self._to_observation_dto(r) for r in obs_rows]

        recent_encounters: list[EncounterDTO] = []
        if DataCategory.ENCOUNTERS in allowed_categories:
            enc_rows = (
                self._db.execute(
                    select(Encounter)
                    .where(Encounter.patient_id == patient_id)
                    .order_by(Encounter.start_at.desc(), Encounter.created_at.desc())
                    .limit(20)
                )
                .scalars()
                .all()
            )
            recent_encounters = [EncounterDTO.model_validate(r) for r in enc_rows]

        return PatientSummaryDTO(
            patient=PatientDTO.model_validate(patient),
            profile=profile_dto,
            identifiers=identifier_dtos,
            allergies=allergies,
            conditions=conditions,
            recent_observations=recent_observations,
            recent_encounters=recent_encounters,
            allowed_categories=sorted(allowed_categories, key=lambda c: c.value),
        )

    def update_profile(
        self,
        patient_id: UUID,
        payload: PatientProfileUpdate,
        *,
        actor: ActorContext,
    ) -> PatientProfileDTO:
        if actor.active_role in {ActorRole.PHARMACIST, ActorRole.CAREGIVER}:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Role is not permitted to modify patient demographics.",
            )

        patient = self._get_patient_or_404(patient_id)
        if patient.profile is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Patient profile not found.",
            )

        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(patient.profile, field, value)

        self._db.commit()
        self._db.refresh(patient.profile)

        self._record_audit(
            actor,
            patient_id=patient_id,
            action="patient.profile.update",
            resource_type="patient_profile",
            resource_id=str(patient_id),
        )
        return PatientProfileDTO.model_validate(patient.profile)

    # ------------------------------------------------------------------
    # Allergies, Conditions, Observations
    # ------------------------------------------------------------------

    def list_allergies(self, patient_id: UUID) -> list[AllergyDTO]:
        self._get_patient_or_404(patient_id)
        rows = (
            self._db.execute(
                select(Allergy)
                .where(Allergy.patient_id == patient_id)
                .order_by(Allergy.created_at.desc())
            )
            .scalars()
            .all()
        )
        return [self._to_allergy_dto(r) for r in rows]

    def create_allergy(
        self,
        patient_id: UUID,
        payload: AllergyCreate,
        *,
        actor: ActorContext,
    ) -> AllergyDTO:
        self._get_patient_or_404(patient_id)
        source_type, verification_status = self._provenance_defaults(actor)
        row = Allergy(
            patient_id=patient_id,
            substance=payload.substance,
            reaction=payload.reaction,
            severity=payload.severity,
            recorded_by_user_id=actor.user_id,
            recorded_by_role=actor.active_role.value,
            organization_id=actor.organization_id,
            source_type=source_type.value,
            verification_status=verification_status.value,
            data_category=DataCategory.ALLERGIES.value,
            effective_at=payload.effective_at,
        )
        self._db.add(row)
        self._db.commit()
        self._db.refresh(row)

        self._record_audit(
            actor,
            patient_id=patient_id,
            action="allergy.create",
            resource_type="allergy",
            resource_id=str(row.id),
        )
        return self._to_allergy_dto(row)

    def list_conditions(self, patient_id: UUID) -> list[ClinicalConditionDTO]:
        self._get_patient_or_404(patient_id)
        rows = (
            self._db.execute(
                select(ClinicalCondition)
                .where(ClinicalCondition.patient_id == patient_id)
                .order_by(ClinicalCondition.created_at.desc())
            )
            .scalars()
            .all()
        )
        return [self._to_condition_dto(r) for r in rows]

    def create_condition(
        self,
        patient_id: UUID,
        payload: ClinicalConditionCreate,
        *,
        actor: ActorContext,
    ) -> ClinicalConditionDTO:
        self._get_patient_or_404(patient_id)
        source_type, verification_status = self._provenance_defaults(actor)
        row = ClinicalCondition(
            patient_id=patient_id,
            label=payload.label,
            icd_or_code=payload.icd_or_code,
            clinical_status=payload.clinical_status,
            onset_date=payload.onset_date,
            linked_condition_case_id=payload.linked_condition_case_id,
            recorded_by_user_id=actor.user_id,
            recorded_by_role=actor.active_role.value,
            organization_id=actor.organization_id,
            source_type=source_type.value,
            verification_status=verification_status.value,
            data_category=DataCategory.GENERAL_CONDITIONS.value,
            effective_at=payload.effective_at,
        )
        self._db.add(row)
        self._db.commit()
        self._db.refresh(row)

        self._record_audit(
            actor,
            patient_id=patient_id,
            action="condition.create",
            resource_type="clinical_condition",
            resource_id=str(row.id),
        )
        return self._to_condition_dto(row)

    def list_observations(
        self,
        patient_id: UUID,
        *,
        condition_case_id: UUID | None = None,
    ) -> list[ObservationDTO]:
        self._get_patient_or_404(patient_id)
        stmt = select(Observation).where(Observation.patient_id == patient_id)
        if condition_case_id is not None:
            stmt = stmt.where(Observation.condition_case_id == condition_case_id)
        stmt = stmt.order_by(Observation.effective_at.desc(), Observation.created_at.desc())
        rows = self._db.execute(stmt).scalars().all()
        return [self._to_observation_dto(r) for r in rows]

    def create_observation(
        self,
        patient_id: UUID,
        payload: ObservationCreate,
        *,
        actor: ActorContext,
    ) -> ObservationDTO:
        self._get_patient_or_404(patient_id)
        source_type, verification_status = self._provenance_defaults(actor)
        effective_at = payload.effective_at or utc_now()
        row = Observation(
            patient_id=patient_id,
            code=payload.code,
            label=payload.label,
            value_numeric=payload.value_numeric,
            value_text=payload.value_text,
            unit=payload.unit,
            condition_case_id=payload.condition_case_id,
            recorded_by_user_id=actor.user_id,
            recorded_by_role=actor.active_role.value,
            organization_id=actor.organization_id,
            source_type=source_type.value,
            verification_status=verification_status.value,
            data_category=DataCategory.OBSERVATIONS.value,
            effective_at=effective_at,
        )
        self._db.add(row)
        self._db.commit()
        self._db.refresh(row)

        self._record_audit(
            actor,
            patient_id=patient_id,
            action="observation.create",
            resource_type="observation",
            resource_id=str(row.id),
        )
        return self._to_observation_dto(row)

    # ------------------------------------------------------------------
    # Encounters & Clinical Notes
    # ------------------------------------------------------------------

    def list_encounters(self, patient_id: UUID) -> list[EncounterDTO]:
        self._get_patient_or_404(patient_id)
        rows = (
            self._db.execute(
                select(Encounter)
                .where(Encounter.patient_id == patient_id)
                .order_by(Encounter.start_at.desc(), Encounter.created_at.desc())
            )
            .scalars()
            .all()
        )
        return [EncounterDTO.model_validate(r) for r in rows]

    def create_encounter(
        self,
        patient_id: UUID,
        payload: EncounterCreate,
        *,
        actor: ActorContext,
    ) -> EncounterDTO:
        self._require_clinician(actor, "Only clinicians can author clinical encounters.")
        self._get_patient_or_404(patient_id)

        row = Encounter(
            patient_id=patient_id,
            organization_id=actor.organization_id,
            clinician_user_id=actor.user_id,
            encounter_type=payload.encounter_type,
            start_at=payload.start_at or utc_now(),
            end_at=payload.end_at,
            status=payload.status,
            reason=payload.reason,
        )
        self._db.add(row)
        self._db.commit()
        self._db.refresh(row)

        self._record_audit(
            actor,
            patient_id=patient_id,
            action="encounter.create",
            resource_type="encounter",
            resource_id=str(row.id),
        )
        return EncounterDTO.model_validate(row)

    def get_encounter_patient_id(self, encounter_id: UUID) -> UUID:
        stmt = select(Encounter.patient_id).where(Encounter.id == encounter_id)
        patient_id = self._db.execute(stmt).scalar_one_or_none()
        if patient_id is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Encounter not found.",
            )
        return patient_id

    def list_notes(self, encounter_id: UUID) -> list[ClinicalNoteDTO]:
        self.get_encounter_patient_id(encounter_id)
        rows = (
            self._db.execute(
                select(ClinicalNote)
                .where(ClinicalNote.encounter_id == encounter_id)
                .order_by(ClinicalNote.created_at.asc())
            )
            .scalars()
            .all()
        )
        return [ClinicalNoteDTO.model_validate(r) for r in rows]

    def create_note(
        self,
        encounter_id: UUID,
        payload: ClinicalNoteCreate,
        *,
        actor: ActorContext,
    ) -> ClinicalNoteDTO:
        self._require_clinician(actor, "Only clinicians can author clinical notes.")
        encounter = self._db.execute(
            select(Encounter).where(Encounter.id == encounter_id)
        ).scalar_one_or_none()
        if encounter is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Encounter not found.",
            )

        if payload.parent_note_id is not None:
            parent = self._db.execute(
                select(ClinicalNote).where(
                    ClinicalNote.id == payload.parent_note_id,
                    ClinicalNote.encounter_id == encounter_id,
                )
            ).scalar_one_or_none()
            if parent is None:
                raise WaselCareError(
                    status_code=404,
                    code=ErrorCode.RESOURCE_NOT_FOUND,
                    message="Parent clinical note not found on this encounter.",
                )

        # AI-generated notes MUST start as draft and require explicit human signing.
        if payload.ai_generation_id is not None:
            effective_status = "draft"
            signed_at: datetime | None = None
        else:
            effective_status = payload.signature_status
            signed_at = utc_now() if effective_status == "signed" else None

        note = ClinicalNote(
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            author_user_id=actor.user_id,
            author_role=actor.active_role.value,
            organization_id=actor.organization_id,
            note_type=payload.note_type,
            body=payload.body,
            signature_status=effective_status,
            signed_at=signed_at,
            parent_note_id=payload.parent_note_id,
            ai_generation_id=payload.ai_generation_id,
        )
        self._db.add(note)
        self._db.commit()
        self._db.refresh(note)

        self._record_audit(
            actor,
            patient_id=encounter.patient_id,
            action="clinical_note.create",
            resource_type="clinical_note",
            resource_id=str(note.id),
            metadata_json={"signature_status": note.signature_status},
        )
        if note.signature_status == "signed":
            self._emit_encounter_signed(note, actor=actor)

        return ClinicalNoteDTO.model_validate(note)

    def update_note(
        self,
        encounter_id: UUID,
        note_id: UUID,
        payload: ClinicalNoteUpdate,
        *,
        actor: ActorContext,
    ) -> ClinicalNoteDTO:
        self._require_clinician(actor, "Only clinicians can modify clinical notes.")
        note = self._db.execute(
            select(ClinicalNote).where(
                ClinicalNote.id == note_id,
                ClinicalNote.encounter_id == encounter_id,
            )
        ).scalar_one_or_none()
        if note is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Clinical note not found.",
            )

        if note.signature_status in {"signed", "amended"}:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message=(
                    "Signed or amended clinical notes are immutable. "
                    "Create a signed addendum instead."
                ),
            )

        if payload.body is not None:
            note.body = payload.body

        just_signed = False
        if payload.signature_status == "signed":
            note.signature_status = "signed"
            note.signed_at = utc_now()
            just_signed = True

        self._db.commit()
        self._db.refresh(note)

        self._record_audit(
            actor,
            patient_id=note.patient_id,
            action="clinical_note.update",
            resource_type="clinical_note",
            resource_id=str(note.id),
            metadata_json={"signature_status": note.signature_status},
        )
        if just_signed:
            self._emit_encounter_signed(note, actor=actor)

        return ClinicalNoteDTO.model_validate(note)

    def sign_note(
        self,
        encounter_id: UUID,
        note_id: UUID,
        *,
        actor: ActorContext,
    ) -> ClinicalNoteDTO:
        self._require_clinician(actor, "Only clinicians can sign clinical notes.")
        note = self._db.execute(
            select(ClinicalNote).where(
                ClinicalNote.id == note_id,
                ClinicalNote.encounter_id == encounter_id,
            )
        ).scalar_one_or_none()
        if note is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Clinical note not found.",
            )

        if note.signature_status in {"signed", "amended"}:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message="Clinical note is already signed.",
            )

        note.signature_status = "signed"
        note.signed_at = utc_now()
        self._db.commit()
        self._db.refresh(note)

        self._record_audit(
            actor,
            patient_id=note.patient_id,
            action="clinical_note.sign",
            resource_type="clinical_note",
            resource_id=str(note.id),
        )
        self._emit_encounter_signed(note, actor=actor)
        return ClinicalNoteDTO.model_validate(note)

    # ------------------------------------------------------------------
    # Timeline projection & Confirmed Fact promotion
    # ------------------------------------------------------------------

    def record_timeline_event(self, payload: TimelineEventCreate) -> TimelineEventDTO:
        stmt = select(TimelineEvent).where(
            TimelineEvent.patient_id == payload.patient_id,
            TimelineEvent.source_module == payload.source_module,
            TimelineEvent.source_type == payload.source_type,
            TimelineEvent.source_id == payload.source_id,
            TimelineEvent.event_type == payload.event_type,
        )
        existing = self._db.execute(stmt).scalar_one_or_none()
        if existing is not None:
            existing.event_time = payload.event_time
            existing.title = payload.title
            existing.summary_snippet = payload.summary_snippet
            existing.condition_case_id = payload.condition_case_id
            existing.data_category = payload.data_category.value
            existing.verification_status = payload.verification_status.value
            self._db.commit()
            self._db.refresh(existing)
            return TimelineEventDTO.model_validate(existing)

        row = TimelineEvent(
            patient_id=payload.patient_id,
            event_time=payload.event_time,
            event_type=payload.event_type,
            title=payload.title,
            summary_snippet=payload.summary_snippet,
            source_module=payload.source_module,
            source_type=payload.source_type,
            source_id=payload.source_id,
            condition_case_id=payload.condition_case_id,
            data_category=payload.data_category.value,
            verification_status=payload.verification_status.value,
        )
        self._db.add(row)
        try:
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            existing = self._db.execute(stmt).scalar_one()
            return TimelineEventDTO.model_validate(existing)
        self._db.refresh(row)
        return TimelineEventDTO.model_validate(row)

    def get_timeline(
        self,
        patient_id: UUID,
        allowed_categories: set[DataCategory],
        *,
        condition_case_id: UUID | None = None,
        category: DataCategory | None = None,
        before: datetime | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[TimelineEventDTO]:
        self._get_patient_or_404(patient_id)
        if not allowed_categories:
            return PaginatedResponse[TimelineEventDTO](
                items=[],
                total=0,
                limit=limit,
                offset=offset,
                has_more=False,
            )

        if category is not None and category not in allowed_categories:
            return PaginatedResponse[TimelineEventDTO](
                items=[],
                total=0,
                limit=limit,
                offset=offset,
                has_more=False,
            )

        stmt = select(TimelineEvent).where(
            TimelineEvent.patient_id == patient_id,
            TimelineEvent.data_category.in_([c.value for c in allowed_categories]),
        )
        if condition_case_id is not None:
            stmt = stmt.where(TimelineEvent.condition_case_id == condition_case_id)
        if category is not None:
            stmt = stmt.where(TimelineEvent.data_category == category.value)
        if before is not None:
            stmt = stmt.where(TimelineEvent.event_time < before)

        all_rows = (
            self._db.execute(
                stmt.order_by(TimelineEvent.event_time.desc(), TimelineEvent.created_at.desc())
            )
            .scalars()
            .all()
        )
        total = len(all_rows)
        page_rows = all_rows[offset : offset + limit]
        items = [TimelineEventDTO.model_validate(r) for r in page_rows]
        return PaginatedResponse[TimelineEventDTO](
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + len(items)) < total,
        )

    def promote_confirmed_fact(self, fact: ConfirmedFactPromotionInput) -> bool:
        """Promote a human-confirmed extracted fact into Patient Core records idempotently."""
        category = fact.fact_category.lower()
        src_ref_json = (
            fact.source_reference.model_dump(mode="json")
            if fact.source_reference is not None
            else None
        )
        val = fact.effective_value_json

        if category == DataCategory.ALLERGIES.value:
            existing = self._db.execute(
                select(Allergy.id).where(Allergy.source_fact_id == fact.fact_id)
            ).scalar_one_or_none()
            if existing is not None:
                return False

            substance = str(
                val.get("substance")
                or val.get("allergen")
                or val.get("name")
                or val.get("label")
                or val.get("value")
                or fact.field_path
            )
            reaction = str(val["reaction"]) if val.get("reaction") is not None else None
            # A document that does not state a severity must not produce one (AGENTS.md rule 4).
            severity = str(val.get("severity") or "").lower()
            if severity not in {"mild", "moderate", "severe"}:
                severity = "unknown"

            row = Allergy(
                patient_id=fact.patient_id,
                substance=substance,
                reaction=reaction,
                severity=severity,
                recorded_by_user_id=fact.reviewer_user_id,
                recorded_by_role=fact.reviewer_role.value,
                organization_id=fact.organization_id,
                source_type=ProvenanceSourceType.DOCUMENT_EXTRACTION.value,
                source_id=fact.document_id,
                source_fact_id=fact.fact_id,
                source_reference_json=src_ref_json,
                verification_status=fact.verification_status.value,
                data_category=DataCategory.ALLERGIES.value,
                effective_at=utc_now(),
            )
            self._db.add(row)
            self._db.commit()
            self.record_timeline_event(
                TimelineEventCreate(
                    patient_id=fact.patient_id,
                    event_time=utc_now(),
                    event_type="FactPromoted",
                    title=f"Confirmed allergy: {substance}",
                    source_module="patient_core",
                    source_type="allergy",
                    source_id=row.id,
                    data_category=DataCategory.ALLERGIES,
                    verification_status=fact.verification_status,
                )
            )
            return True

        if category in {DataCategory.GENERAL_CONDITIONS.value, "conditions"}:
            existing = self._db.execute(
                select(ClinicalCondition.id).where(ClinicalCondition.source_fact_id == fact.fact_id)
            ).scalar_one_or_none()
            if existing is not None:
                return False

            label = str(
                val.get("label")
                or val.get("condition")
                or val.get("diagnosis")
                or val.get("name")
                or val.get("value")
                or fact.field_path
            )
            icd_or_code = str(val["icd_or_code"]) if val.get("icd_or_code") is not None else None
            clinical_status = str(val.get("clinical_status") or "active")
            onset_raw = val.get("onset_date")
            onset_date = date.fromisoformat(str(onset_raw)) if onset_raw else None
            case_raw = val.get("linked_condition_case_id")
            linked_case_id = UUID(str(case_raw)) if case_raw else None

            condition = ClinicalCondition(
                patient_id=fact.patient_id,
                label=label,
                icd_or_code=icd_or_code,
                clinical_status=clinical_status,
                onset_date=onset_date,
                linked_condition_case_id=linked_case_id,
                recorded_by_user_id=fact.reviewer_user_id,
                recorded_by_role=fact.reviewer_role.value,
                organization_id=fact.organization_id,
                source_type=ProvenanceSourceType.DOCUMENT_EXTRACTION.value,
                source_id=fact.document_id,
                source_fact_id=fact.fact_id,
                source_reference_json=src_ref_json,
                verification_status=fact.verification_status.value,
                data_category=DataCategory.GENERAL_CONDITIONS.value,
                effective_at=utc_now(),
            )
            self._db.add(condition)
            self._db.commit()
            self.record_timeline_event(
                TimelineEventCreate(
                    patient_id=fact.patient_id,
                    event_time=utc_now(),
                    event_type="FactPromoted",
                    title=f"Confirmed condition: {label}",
                    source_module="patient_core",
                    source_type="clinical_condition",
                    source_id=condition.id,
                    condition_case_id=linked_case_id,
                    data_category=DataCategory.GENERAL_CONDITIONS,
                    verification_status=fact.verification_status,
                )
            )
            return True

        if category in {DataCategory.OBSERVATIONS.value, "vitals", "labs"}:
            existing = self._db.execute(
                select(Observation.id).where(Observation.source_fact_id == fact.fact_id)
            ).scalar_one_or_none()
            if existing is not None:
                return False

            code = str(val.get("code") or fact.field_path)
            label = str(val.get("label") or code)
            val_num_raw = val.get("value_numeric")
            value_numeric = float(val_num_raw) if isinstance(val_num_raw, int | float) else None
            val_text_raw = val.get("value_text")
            value_text = str(val_text_raw) if val_text_raw is not None else None
            if value_numeric is None and value_text is None:
                value_text = str(val.get("value") or fact.field_path)
            unit = str(val["unit"]) if val.get("unit") is not None else None
            eff_raw = val.get("effective_at")
            effective_at = (
                datetime.fromisoformat(str(eff_raw)) if eff_raw else utc_now()
            )
            case_raw = val.get("condition_case_id")
            condition_case_id = UUID(str(case_raw)) if case_raw else None

            observation = Observation(
                patient_id=fact.patient_id,
                code=code,
                label=label,
                value_numeric=value_numeric,
                value_text=value_text,
                unit=unit,
                condition_case_id=condition_case_id,
                recorded_by_user_id=fact.reviewer_user_id,
                recorded_by_role=fact.reviewer_role.value,
                organization_id=fact.organization_id,
                source_type=ProvenanceSourceType.DOCUMENT_EXTRACTION.value,
                source_id=fact.document_id,
                source_fact_id=fact.fact_id,
                source_reference_json=src_ref_json,
                verification_status=fact.verification_status.value,
                data_category=DataCategory.OBSERVATIONS.value,
                effective_at=effective_at,
            )
            self._db.add(observation)
            self._db.commit()
            self.record_timeline_event(
                TimelineEventCreate(
                    patient_id=fact.patient_id,
                    event_time=effective_at,
                    event_type="FactPromoted",
                    title=f"Confirmed observation: {label}",
                    source_module="patient_core",
                    source_type="observation",
                    source_id=observation.id,
                    condition_case_id=condition_case_id,
                    data_category=DataCategory.OBSERVATIONS,
                    verification_status=fact.verification_status,
                )
            )
            return True

        return False
