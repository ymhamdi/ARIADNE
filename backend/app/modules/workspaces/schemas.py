"""Response DTOs of the Professional Workspaces BFF (Member 4).

Section convention in `DoctorPatientBriefDTO`:
- a list (possibly empty) = the clinician is allowed to see it and this is all there is;
- `None` = withheld because the category is outside the clinician's care relationship or grant.
  Withheld generic sections are named in `withheld_sections`.
Condition cases outside scope are dropped silently: naming them would reveal a diagnosis.
"""

from datetime import date, datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import Field, field_validator

from app.modules.coordination.schemas import AppointmentDTO, CareTaskDTO
from app.modules.workspaces.ports import (
    AllergyRef,
    ConditionCaseRef,
    MedicationRef,
    PatientProfileRef,
    TimelineItemRef,
)
from app.shared.enums import DataCategory
from app.shared.schemas import BaseDTO
from app.shared.time import ensure_utc


class _UtcDTO(BaseDTO):
    @field_validator("*", mode="after")
    @classmethod
    def _as_utc(cls, value: Any) -> Any:
        return ensure_utc(value) if isinstance(value, datetime) else value


class BriefSection(str, Enum):
    PROFILE = "profile"
    ALLERGIES = "allergies"
    ACTIVE_MEDICATIONS = "active_medications"
    RECENT_TIMELINE = "recent_timeline"
    CONDITION_CASES = "condition_cases"
    CARE_TASKS = "care_tasks"
    UPCOMING_APPOINTMENTS = "upcoming_appointments"


class DoctorRosterItemDTO(_UtcDTO):
    patient_id: UUID
    display_name: str | None  # None when the profile is not shared with this clinician
    date_of_birth: date | None
    relationship_role: str
    linked_since: datetime
    open_task_count: int | None  # None = care tasks not in scope
    tasks_needing_confirmation: int | None
    next_appointment_at: datetime | None


class DoctorRosterDTO(_UtcDTO):
    organization_id: UUID
    items: list[DoctorRosterItemDTO]
    mock_sections: list[str]
    generated_at: datetime


class DoctorPatientBriefDTO(_UtcDTO):
    patient_id: UUID
    allowed_categories: list[DataCategory]
    profile: PatientProfileRef | None
    allergies: list[AllergyRef] | None
    active_medications: list[MedicationRef] | None
    recent_timeline: list[TimelineItemRef] | None
    active_condition_cases: list[ConditionCaseRef]
    open_care_tasks: list[CareTaskDTO] | None
    tasks_needing_confirmation: list[CareTaskDTO] | None
    upcoming_appointments: list[AppointmentDTO] | None
    withheld_sections: list[BriefSection]
    mock_sections: list[BriefSection]
    generated_at: datetime


class PharmacyDispenseRecordDTO(_UtcDTO):
    """Least-privilege dispense log row: prescription lines only, no patient id, no history."""

    dispense_id: UUID
    prescription_id: UUID
    dispensed_at: datetime
    drug_name: str
    dose_text: str | None
    quantity_dispensed: int
    remaining_quantity: int
    dispense_type: str
    dispensed_by_user_id: UUID
    patient_reference: str


class PharmacyDispenseHistoryDTO(_UtcDTO):
    pharmacy_org_id: UUID
    items: list[PharmacyDispenseRecordDTO]
    total: int
    limit: int
    offset: int
    has_more: bool
    is_mock: bool


class ClinicianShareQrCreate(BaseDTO):
    suggested_categories: list[DataCategory] = Field(
        default_factory=lambda: [
            DataCategory.PROFILE,
            DataCategory.ALLERGIES,
            DataCategory.GENERAL_CONDITIONS,
            DataCategory.MEDICATIONS,
            DataCategory.DOCUMENTS,
            DataCategory.ENCOUNTERS,
        ],
        min_length=1,
    )


class ClinicianShareQrDTO(_UtcDTO):
    qr_token: str
    share_path: str
    expires_at: datetime
    clinician_user_id: UUID
    clinician_name: str
    organization_id: UUID
    organization_name: str
    suggested_categories: list[DataCategory]


class ClinicianShareQrResolveDTO(_UtcDTO):
    clinician_user_id: UUID
    clinician_name: str
    organization_id: UUID
    organization_name: str
    suggested_categories: list[DataCategory]
    expires_at: datetime
