"""Pydantic v2 schemas for `medication` APIs, pharmacy verification, and contracts."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.shared.enums import PrescriptionStatus
from app.shared.schemas import BaseDTO, ProvenanceMetadata


class MedicationCaseLinkCreate(BaseDTO):
    condition_case_id: UUID
    indication_note: str | None = Field(default=None, max_length=500)


class MedicationCaseLinkDTO(BaseDTO):
    id: UUID
    medication_id: UUID
    condition_case_id: UUID
    indication_note: str | None = None
    created_at: datetime


class MedicationStatementCreate(BaseDTO):
    drug_name: str = Field(min_length=1, max_length=200)
    drug_code: str | None = Field(default=None, max_length=64)
    dose_text: str = Field(min_length=1, max_length=120)
    route: str | None = Field(default=None, max_length=64)
    frequency: str | None = Field(default=None, max_length=120)
    status: Literal["active", "stopped", "completed"] = "active"
    effective_at: datetime | None = None
    condition_case_ids: list[UUID] = Field(default_factory=list)
    indication_note: str | None = Field(default=None, max_length=500)


class MedicationStatementDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    drug_name: str
    drug_code: str | None = None
    dose_text: str
    route: str | None = None
    frequency: str | None = None
    status: str
    prescription_line_id: UUID | None = None
    case_links: list[MedicationCaseLinkDTO] = Field(default_factory=list)
    provenance: ProvenanceMetadata


class PrescriptionLineCreate(BaseDTO):
    drug_name: str = Field(min_length=1, max_length=200)
    drug_code: str | None = Field(default=None, max_length=64)
    dose_text: str = Field(min_length=1, max_length=120)
    route: str | None = Field(default=None, max_length=64)
    frequency: str | None = Field(default=None, max_length=120)
    prescribed_quantity: int = Field(ge=1, le=10000)
    duration_text: str | None = Field(default=None, max_length=120)
    instructions: str | None = Field(default=None, max_length=1000)
    condition_case_ids: list[UUID] = Field(default_factory=list)


class PrescriptionCreate(BaseDTO):
    encounter_id: UUID | None = None
    valid_until: datetime | None = None
    prescriber_name: str | None = Field(default=None, max_length=120)
    organization_name: str | None = Field(default=None, max_length=160)
    signature_ref: str | None = Field(default=None, max_length=255)
    lines: list[PrescriptionLineCreate] = Field(min_length=1)


class DispenseEventDTO(BaseDTO):
    id: UUID
    prescription_line_id: UUID
    pharmacy_org_id: UUID
    pharmacist_user_id: UUID
    dispensed_quantity: int
    dispense_type: str
    dispensed_at: datetime
    idempotency_key: str | None = None
    notes: str | None = None


class PrescriptionLineDTO(BaseDTO):
    id: UUID
    prescription_id: UUID
    drug_name: str
    drug_code: str | None = None
    dose_text: str
    route: str | None = None
    frequency: str | None = None
    prescribed_quantity: int
    dispensed_quantity_total: int
    remaining_quantity: int
    duration_text: str | None = None
    instructions: str | None = None
    dispense_events: list[DispenseEventDTO] = Field(default_factory=list)


class PrescriptionDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    prescriber_user_id: UUID
    prescriber_name: str | None = None
    organization_id: UUID | None = None
    organization_name: str | None = None
    encounter_id: UUID | None = None
    issued_at: datetime
    valid_until: datetime | None = None
    status: PrescriptionStatus
    signature_ref: str | None = None
    lines: list[PrescriptionLineDTO] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class PrescriptionCreatedDTO(BaseDTO):
    prescription: PrescriptionDTO
    verification_code: str


class PharmacyVerifyRequest(BaseDTO):
    prescription_id: UUID
    verification_code: str = Field(min_length=6, max_length=128)


class PharmacyPrescriptionLineDTO(BaseDTO):
    id: UUID
    drug_name: str
    drug_code: str | None = None
    dose_text: str
    route: str | None = None
    frequency: str | None = None
    prescribed_quantity: int
    dispensed_quantity_total: int
    remaining_quantity: int
    duration_text: str | None = None
    instructions: str | None = None


class PharmacyPrescriptionDTO(BaseDTO):
    """Least-privilege pharmacy view: zero unrelated diagnoses, notes, or timeline."""

    prescription_id: UUID
    status: PrescriptionStatus
    issued_at: datetime
    valid_until: datetime | None = None
    prescriber_name: str | None = None
    organization_name: str | None = None
    patient_initials: str | None = None
    severe_drug_allergy_warnings: list[str] = Field(default_factory=list)
    lines: list[PharmacyPrescriptionLineDTO] = Field(default_factory=list)


class DispenseEventCreate(BaseDTO):
    verification_code: str = Field(min_length=6, max_length=128)
    prescription_line_id: UUID
    dispensed_quantity: int = Field(ge=1, le=10000)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    notes: str | None = Field(default=None, max_length=1000)


class MedicationReviewFlagDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    prescription_ids: list[str] = Field(default_factory=list)
    flag_type: str
    explanation: str
    status: str
    reviewed_by_user_id: UUID | None = None
    source_type: str
    created_at: datetime


class PharmacyDispenseRecordDTO(BaseDTO):
    """Least-privilege pharmacy dispense history row (initials only)."""

    dispense_id: UUID
    prescription_id: UUID
    dispensed_at: datetime
    drug_name: str
    dose_text: str | None = None
    quantity_dispensed: int
    remaining_quantity: int
    dispense_type: str
    dispensed_by_user_id: UUID
    patient_reference: str
