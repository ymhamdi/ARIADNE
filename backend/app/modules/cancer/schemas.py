"""Pydantic v2 request/response DTOs for the Cancer module.

Field names follow docs/contracts/data-dictionary.md (section 6).

Safety design:
- Every *input* schema uses `extra="forbid"`: unknown fields (e.g. `dose_mg`, or a client-supplied
  `verification_status`) are rejected with 422 instead of being silently dropped. Provenance is
  always derived server-side from the verified `ActorContext`.
- No schema carries dose, dosage, quantity or regimen-selection fields.
"""

from datetime import date, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.cancer.enums import (
    SESSION_INITIAL_STATUSES,
    ChemoCycleStatus,
    TreatmentPlanStatus,
    TreatmentSessionStatus,
)
from app.shared.enums import ActorRole, ConditionCaseStatus, VerificationStatus
from app.shared.schemas import BaseDTO
from app.shared.time import ensure_utc, utc_now

#: Technical input bound only (protects storage); it is not a clinical rule.
MAX_PLANNED_CYCLES = 100
#: Tolerated client clock skew when rejecting future-dated onsets.
_CLOCK_SKEW = timedelta(minutes=5)

UTCDateTime = Annotated[datetime, AfterValidator(ensure_utc)]
RequestedTestName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


class _StrictInput(BaseModel):
    """Base for request bodies: reject unknown fields, trim strings."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# --------------------------------------------------------------------------------------------
# Oncology profile (CancerCase)
# --------------------------------------------------------------------------------------------


class CancerProfileUpdate(_StrictInput):
    """PATCH body. First PATCH creates the profile and must include `diagnosis_label`."""

    diagnosis_label: str | None = Field(default=None, min_length=1, max_length=200)
    diagnosis_date: date | None = None
    stage_summary: str | None = Field(default=None, max_length=500)
    oncology_team_summary: str | None = Field(default=None, max_length=500)

    @field_validator("diagnosis_date")
    @classmethod
    def _not_future(cls, value: date | None) -> date | None:
        if value is not None and value > utc_now().date():
            raise ValueError("diagnosis_date cannot be in the future.")
        return value


class CancerProfileDTO(BaseDTO):
    condition_case_id: UUID
    patient_id: UUID
    diagnosis_label: str
    diagnosis_date: date | None
    stage_summary: str | None
    oncology_team_summary: str | None
    verification_status: VerificationStatus
    recorded_by_user_id: UUID
    recorded_by_role: ActorRole
    created_at: UTCDateTime
    updated_at: UTCDateTime


# --------------------------------------------------------------------------------------------
# Treatment plans & chemo cycles
# --------------------------------------------------------------------------------------------


class ChemoCycleCreate(_StrictInput):
    cycle_number: int = Field(ge=1, le=MAX_PLANNED_CYCLES)
    planned_start_date: date | None = None


class TreatmentPlanCreate(_StrictInput):
    """Clinician-entered plan. `regimen_name`/`protocol_ref` are free-text references to a
    protocol chosen by the clinician; the platform never selects or computes a regimen."""

    regimen_name: str = Field(min_length=1, max_length=200)
    protocol_ref: str | None = Field(default=None, max_length=200)
    planned_cycles: int = Field(ge=1, le=MAX_PLANNED_CYCLES)
    start_date: date | None = None
    status: TreatmentPlanStatus = TreatmentPlanStatus.ACTIVE
    cycles: list[ChemoCycleCreate] = Field(default_factory=list, max_length=MAX_PLANNED_CYCLES)

    @model_validator(mode="after")
    def _validate_cycles(self) -> "TreatmentPlanCreate":
        numbers = [cycle.cycle_number for cycle in self.cycles]
        if len(numbers) != len(set(numbers)):
            raise ValueError("cycle_number values must be unique within a plan.")
        if any(number > self.planned_cycles for number in numbers):
            raise ValueError("cycle_number cannot exceed planned_cycles.")
        return self


class ChemoCycleDTO(BaseDTO):
    id: UUID
    treatment_plan_id: UUID
    cycle_number: int
    planned_start_date: date | None
    status: ChemoCycleStatus


class ChemoCycleStatusUpdate(_StrictInput):
    status: ChemoCycleStatus


class TreatmentPlanDTO(BaseDTO):
    id: UUID
    condition_case_id: UUID
    patient_id: UUID
    regimen_name: str
    protocol_ref: str | None
    planned_cycles: int
    start_date: date | None
    status: TreatmentPlanStatus
    approved_by_clinician_id: UUID
    organization_id: UUID | None
    #: Plans can only be authored by a clinician, so they are always clinician-verified.
    verification_status: VerificationStatus = VerificationStatus.CLINICIAN_VERIFIED
    cycles: list[ChemoCycleDTO] = Field(default_factory=list)
    created_at: UTCDateTime
    updated_at: UTCDateTime


# --------------------------------------------------------------------------------------------
# Treatment sessions
# --------------------------------------------------------------------------------------------


class TreatmentSessionCreate(_StrictInput):
    cycle_id: UUID
    scheduled_at: UTCDateTime
    actual_at: UTCDateTime | None = None
    status: TreatmentSessionStatus = TreatmentSessionStatus.SCHEDULED
    facility_org_id: UUID | None = None
    clinician_note_ref: UUID | None = None

    @model_validator(mode="after")
    def _validate_initial_state(self) -> "TreatmentSessionCreate":
        if self.status not in SESSION_INITIAL_STATUSES:
            allowed = sorted(s.value for s in SESSION_INITIAL_STATUSES)
            raise ValueError(f"A new session must start in one of {allowed}.")
        if self.status == TreatmentSessionStatus.COMPLETED and self.actual_at is None:
            raise ValueError("actual_at is required when recording a completed session.")
        if self.status == TreatmentSessionStatus.SCHEDULED and self.actual_at is not None:
            raise ValueError("actual_at must be empty for a session that is only scheduled.")
        return self


class TreatmentSessionStatusUpdate(_StrictInput):
    status: TreatmentSessionStatus
    actual_at: UTCDateTime | None = None
    scheduled_at: UTCDateTime | None = None


class TreatmentSessionDTO(BaseDTO):
    id: UUID
    cycle_id: UUID
    condition_case_id: UUID
    patient_id: UUID
    facility_org_id: UUID | None
    scheduled_at: UTCDateTime
    actual_at: UTCDateTime | None
    status: TreatmentSessionStatus
    clinician_note_ref: UUID | None
    recorded_by_user_id: UUID
    #: Sessions can only be recorded by a clinician.
    verification_status: VerificationStatus = VerificationStatus.CLINICIAN_VERIFIED
    created_at: UTCDateTime
    updated_at: UTCDateTime


# --------------------------------------------------------------------------------------------
# Symptom reports
# --------------------------------------------------------------------------------------------


class CancerSymptomReportCreate(_StrictInput):
    """Side-effect report. `verification_status` is NOT accepted from clients."""

    symptom_name: str = Field(min_length=1, max_length=120)
    severity_grade: int = Field(ge=1, le=5)
    onset_at: UTCDateTime | None = None
    patient_note: str | None = Field(default=None, max_length=2000)

    @field_validator("onset_at")
    @classmethod
    def _onset_not_future(cls, value: datetime | None) -> datetime | None:
        if value is not None and value > utc_now() + _CLOCK_SKEW:
            raise ValueError("onset_at cannot be in the future.")
        return value


class CancerSymptomReportDTO(BaseDTO):
    id: UUID
    condition_case_id: UUID
    patient_id: UUID
    symptom_name: str
    severity_grade: int
    onset_at: UTCDateTime | None
    patient_note: str | None
    verification_status: VerificationStatus
    recorded_by_user_id: UUID
    recorded_by_role: ActorRole
    created_at: UTCDateTime


# --------------------------------------------------------------------------------------------
# Follow-ups
# --------------------------------------------------------------------------------------------


class OncologyFollowUpCreate(_StrictInput):
    due_date: date
    requested_tests: list[RequestedTestName] = Field(default_factory=list, max_length=20)
    pending_result: bool = True
    owner_user_id: UUID | None = None
    care_task_id: UUID | None = None


class OncologyFollowUpDTO(BaseDTO):
    id: UUID
    condition_case_id: UUID
    patient_id: UUID
    due_date: date
    requested_tests: list[str]
    pending_result: bool
    owner_user_id: UUID
    care_task_id: UUID | None
    created_at: UTCDateTime
    updated_at: UTCDateTime


# --------------------------------------------------------------------------------------------
# CancerServiceProtocol read DTOs (consumed by Member 6 AI orchestrator, Member 4 workspaces)
# --------------------------------------------------------------------------------------------


class TreatmentPlanSummaryDTO(BaseDTO):
    treatment_plan_id: UUID
    regimen_name: str
    protocol_ref: str | None
    status: TreatmentPlanStatus
    planned_cycles: int
    completed_cycles: int
    start_date: date | None


class CancerSummaryDTO(BaseDTO):
    """Permission-agnostic oncology summary. Callers MUST authorize `DataCategory.CANCER` first."""

    condition_case_id: UUID
    patient_id: UUID
    case_status: ConditionCaseStatus
    profile_status: Literal["recorded", "pending"]
    profile: CancerProfileDTO | None
    treatment_plans: list[TreatmentPlanSummaryDTO]
    next_session_at: UTCDateTime | None
    pending_follow_ups: int
    recent_symptom_reports: list[CancerSymptomReportDTO]
    generated_at: UTCDateTime
