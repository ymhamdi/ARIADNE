"""Pydantic v2 schemas for `patient_core` APIs and service contracts."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.shared.enums import (
    ActorRole,
    DataCategory,
    ProvenanceSourceType,
    VerificationStatus,
)
from app.shared.schemas import BaseDTO, ProvenanceMetadata, SourceReferenceDTO


class PatientIdentifierCreate(BaseDTO):
    system: str = Field(min_length=2, max_length=100)
    value: str = Field(min_length=1, max_length=120)
    issuer_org_id: UUID | None = None


class PatientIdentifierDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    system: str
    value: str
    issuer_org_id: UUID | None = None
    created_at: datetime


class PatientProfileCreate(BaseDTO):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    date_of_birth: date | None = None
    sex_at_birth: str | None = Field(default=None, max_length=32)
    blood_type: str | None = Field(default=None, max_length=16)
    preferred_language: str | None = Field(default="fr", max_length=16)
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_phone: str | None = Field(default=None, max_length=32)


class PatientProfileUpdate(BaseDTO):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    date_of_birth: date | None = None
    sex_at_birth: str | None = Field(default=None, max_length=32)
    blood_type: str | None = Field(default=None, max_length=16)
    preferred_language: str | None = Field(default=None, max_length=16)
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_phone: str | None = Field(default=None, max_length=32)


class PatientProfileDTO(BaseDTO):
    patient_id: UUID
    first_name: str
    last_name: str
    date_of_birth: date | None = None
    sex_at_birth: str | None = None
    blood_type: str | None = None
    preferred_language: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    created_at: datetime
    updated_at: datetime


class PatientCreateRequest(PatientProfileCreate):
    initial_clinician_user_id: UUID | None = None
    identifiers: list[PatientIdentifierCreate] = Field(default_factory=list)


class PatientDTO(BaseDTO):
    id: UUID
    user_id: UUID | None = None
    profile_status: Literal["provisional", "active"]
    created_by_org_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


class PatientCreateResponseDTO(BaseDTO):
    patient: PatientDTO
    profile: PatientProfileDTO
    identifiers: list[PatientIdentifierDTO] = Field(default_factory=list)
    claim_code: str | None = None


class PatientClaimRequest(BaseDTO):
    claim_code: str = Field(min_length=6, max_length=128)


class PatientClaimResponseDTO(BaseDTO):
    patient: PatientDTO
    profile: PatientProfileDTO


class PatientMeResponseDTO(BaseDTO):
    patient: PatientDTO
    profile: PatientProfileDTO | None = None


class AllergyCreate(BaseDTO):
    substance: str = Field(min_length=1, max_length=200)
    reaction: str | None = Field(default=None, max_length=300)
    severity: Literal["mild", "moderate", "severe", "unknown"] = "unknown"
    effective_at: datetime | None = None


class AllergyDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    substance: str
    reaction: str | None = None
    severity: str
    provenance: ProvenanceMetadata


class ClinicalConditionCreate(BaseDTO):
    label: str = Field(min_length=1, max_length=255)
    icd_or_code: str | None = Field(default=None, max_length=64)
    clinical_status: Literal["active", "resolved", "inactive"] = "active"
    onset_date: date | None = None
    linked_condition_case_id: UUID | None = None
    effective_at: datetime | None = None


class ClinicalConditionDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    label: str
    icd_or_code: str | None = None
    clinical_status: str
    onset_date: date | None = None
    linked_condition_case_id: UUID | None = None
    provenance: ProvenanceMetadata


class ObservationCreate(BaseDTO):
    code: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=200)
    value_numeric: float | None = None
    value_text: str | None = Field(default=None, max_length=500)
    unit: str | None = Field(default=None, max_length=40)
    effective_at: datetime | None = None
    condition_case_id: UUID | None = None

    @model_validator(mode="after")
    def validate_value_present(self) -> "ObservationCreate":
        if self.value_numeric is None and (self.value_text is None or not self.value_text.strip()):
            raise ValueError("Either value_numeric or value_text must be provided.")
        return self


class ObservationDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    code: str
    label: str
    value_numeric: float | None = None
    value_text: str | None = None
    unit: str | None = None
    effective_at: datetime
    condition_case_id: UUID | None = None
    provenance: ProvenanceMetadata


class EncounterCreate(BaseDTO):
    encounter_type: Literal[
        "consultation",
        "hospitalization",
        "discharge",
        "telehealth",
        "emergency",
        "follow_up",
    ] = "consultation"
    start_at: datetime | None = None
    end_at: datetime | None = None
    status: Literal["planned", "in_progress", "completed", "cancelled"] = "in_progress"
    reason: str | None = Field(default=None, max_length=500)


class EncounterDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    organization_id: UUID | None = None
    clinician_user_id: UUID
    encounter_type: str
    start_at: datetime
    end_at: datetime | None = None
    status: str
    reason: str | None = None
    created_at: datetime
    updated_at: datetime


class ClinicalNoteCreate(BaseDTO):
    note_type: Literal["consultation", "progress", "discharge", "addendum"] = "consultation"
    body: str = Field(min_length=1)
    signature_status: Literal["draft", "signed"] = "draft"
    parent_note_id: UUID | None = None
    ai_generation_id: UUID | None = None


class ClinicalNoteUpdate(BaseDTO):
    body: str | None = Field(default=None, min_length=1)
    signature_status: Literal["draft", "signed"] | None = None


class ClinicalNoteDTO(BaseDTO):
    id: UUID
    encounter_id: UUID
    patient_id: UUID
    author_user_id: UUID
    author_role: ActorRole
    organization_id: UUID | None = None
    note_type: str
    body: str
    signature_status: Literal["draft", "signed", "amended"]
    signed_at: datetime | None = None
    parent_note_id: UUID | None = None
    ai_generation_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


class TimelineEventCreate(BaseDTO):
    patient_id: UUID
    event_time: datetime
    event_type: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=255)
    summary_snippet: str | None = Field(default=None, max_length=500)
    source_module: str = Field(min_length=1, max_length=64)
    source_type: str = Field(min_length=1, max_length=64)
    source_id: UUID
    condition_case_id: UUID | None = None
    data_category: DataCategory
    verification_status: VerificationStatus


class TimelineEventDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    event_time: datetime
    event_type: str
    title: str
    summary_snippet: str | None = None
    source_module: str
    source_type: str
    source_id: UUID
    condition_case_id: UUID | None = None
    data_category: DataCategory
    verification_status: VerificationStatus
    created_at: datetime


class PatientSummaryDTO(BaseDTO):
    patient: PatientDTO
    profile: PatientProfileDTO | None = None
    identifiers: list[PatientIdentifierDTO] = Field(default_factory=list)
    allergies: list[AllergyDTO] = Field(default_factory=list)
    conditions: list[ClinicalConditionDTO] = Field(default_factory=list)
    recent_observations: list[ObservationDTO] = Field(default_factory=list)
    recent_encounters: list[EncounterDTO] = Field(default_factory=list)
    allowed_categories: list[DataCategory] = Field(default_factory=list)


class ConfirmedFactPromotionInput(BaseDTO):
    """Cross-module DTO used when promoting a confirmed document fact into Patient Core."""

    fact_id: UUID
    document_id: UUID
    patient_id: UUID
    fact_category: str
    field_path: str
    effective_value_json: dict[str, object]
    verification_status: VerificationStatus
    reviewer_user_id: UUID
    reviewer_role: ActorRole
    organization_id: UUID | None = None
    source_reference: SourceReferenceDTO | None = None


def build_provenance(
    *,
    recorded_by_user_id: UUID,
    recorded_by_role: str,
    organization_id: UUID | None,
    source_type: str,
    source_id: UUID | None,
    source_reference_json: dict[str, object] | None,
    verification_status: str,
    data_category: str,
    created_at: datetime,
    updated_at: datetime,
    effective_at: datetime | None,
) -> ProvenanceMetadata:
    """Assemble canonical `ProvenanceMetadata` from persisted entity fields."""
    source_ref = (
        SourceReferenceDTO.model_validate(source_reference_json)
        if source_reference_json is not None
        else None
    )
    return ProvenanceMetadata(
        recorded_by_user_id=recorded_by_user_id,
        recorded_by_role=ActorRole(recorded_by_role),
        organization_id=organization_id,
        source_type=ProvenanceSourceType(source_type),
        source_id=source_id,
        source_reference=source_ref,
        verification_status=VerificationStatus(verification_status),
        data_category=DataCategory(data_category),
        created_at=created_at,
        updated_at=updated_at,
        effective_at=effective_at,
    )
