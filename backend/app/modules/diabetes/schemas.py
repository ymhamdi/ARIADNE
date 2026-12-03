"""Pydantic v2 request/response DTOs for the Diabetes module (Member 7).

Field names align with docs/contracts/data-dictionary.md (section 6).

Safety design:
- All request input models use `extra="forbid"`, rejecting unknown fields (such as client-supplied
  `verification_status` or medication/insulin dosing fields) with 422.
- Provenance (`verification_status`, `recorded_by_user_id`, `recorded_by_role`) is always derived
  server-side from the authenticated `ActorContext`.
- No insulin or medication dose adjustment fields exist anywhere in these schemas.
"""

from datetime import date, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.diabetes.enums import DiabetesType, GlucoseContext, GlucoseUnit
from app.shared.enums import ActorRole, ConditionCaseStatus, VerificationStatus
from app.shared.schemas import BaseDTO, PaginatedResponse
from app.shared.time import ensure_utc, utc_now

MG_DL_PER_MMOL_L = 18.0182
MAX_GLUCOSE_MG_DL = 2000.0
MAX_GLUCOSE_MMOL_L = round(MAX_GLUCOSE_MG_DL / MG_DL_PER_MMOL_L, 2)
MAX_HBA1C_PERCENT = 30.0
ALLOWED_TREND_WINDOWS = (7, 14, 30)
_CLOCK_SKEW = timedelta(minutes=5)

UTCDateTime = Annotated[datetime, AfterValidator(ensure_utc)]


class _StrictInput(BaseModel):
    """Base for request payloads: reject unknown fields and trim strings."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# --------------------------------------------------------------------------------------------
# Diabetes profile & monitoring plan
# --------------------------------------------------------------------------------------------


class DiabetesMonitoringPlanDTO(BaseDTO):
    id: UUID
    condition_case_id: UUID
    frequency_instructions: str
    defined_by_clinician_id: UUID
    created_at: UTCDateTime
    updated_at: UTCDateTime


class DiabetesProfileUpdate(_StrictInput):
    """Clinician-only PATCH body for diabetes profile, target range, and monitoring plan."""

    diabetes_type: DiabetesType | None = None
    diagnosis_date: date | None = None
    target_fasting_min: float | None = Field(default=None, gt=0.0, le=MAX_GLUCOSE_MG_DL)
    target_fasting_max: float | None = Field(default=None, gt=0.0, le=MAX_GLUCOSE_MG_DL)
    frequency_instructions: str | None = Field(default=None, min_length=1, max_length=1000)

    @field_validator("diagnosis_date")
    @classmethod
    def _diagnosis_not_future(cls, value: date | None) -> date | None:
        if value is not None and value > utc_now().date():
            raise ValueError("diagnosis_date cannot be in the future.")
        return value

    @model_validator(mode="after")
    def _validate_target_pair(self) -> "DiabetesProfileUpdate":
        if (
            self.target_fasting_min is not None
            and self.target_fasting_max is not None
            and self.target_fasting_max <= self.target_fasting_min
        ):
            raise ValueError("target_fasting_max must be greater than target_fasting_min.")
        return self


class DiabetesProfileDTO(BaseDTO):
    condition_case_id: UUID
    patient_id: UUID
    diabetes_type: DiabetesType
    diagnosis_date: date | None
    target_fasting_min: float | None
    target_fasting_max: float | None
    verification_status: VerificationStatus
    recorded_by_user_id: UUID
    recorded_by_role: ActorRole
    monitoring_plan: DiabetesMonitoringPlanDTO | None = None
    created_at: UTCDateTime
    updated_at: UTCDateTime


# --------------------------------------------------------------------------------------------
# Glucose readings & deterministic trend stats
# --------------------------------------------------------------------------------------------


class GlucoseReadingCreate(_StrictInput):
    """Glucose measurement input (`mg/dL` or `mmol/L`, normalized server-side)."""

    value: float = Field(gt=0.0)
    unit: GlucoseUnit = GlucoseUnit.MG_DL
    measured_at: UTCDateTime | None = None
    context: GlucoseContext
    source_device: str | None = Field(default=None, max_length=120)

    @field_validator("measured_at")
    @classmethod
    def _measured_not_future(cls, value: datetime | None) -> datetime | None:
        if value is not None and value > utc_now() + _CLOCK_SKEW:
            raise ValueError("measured_at cannot be in the future.")
        return value

    @model_validator(mode="after")
    def _validate_unit_bounds(self) -> "GlucoseReadingCreate":
        if self.unit == GlucoseUnit.MG_DL and self.value > MAX_GLUCOSE_MG_DL:
            raise ValueError(f"Glucose reading in mg/dL must be <= {MAX_GLUCOSE_MG_DL}.")
        if self.unit == GlucoseUnit.MMOL_L and self.value > MAX_GLUCOSE_MMOL_L:
            raise ValueError(f"Glucose reading in mmol/L must be <= {MAX_GLUCOSE_MMOL_L}.")
        return self


class GlucoseReadingDTO(BaseDTO):
    id: UUID
    condition_case_id: UUID
    patient_id: UUID
    value_mg_dl: float
    value_mmol_l: float
    original_value: float
    original_unit: GlucoseUnit
    measured_at: UTCDateTime
    context: GlucoseContext
    source_device: str | None
    verification_status: VerificationStatus
    recorded_by_user_id: UUID
    recorded_by_role: ActorRole
    created_at: UTCDateTime


class GlucoseTrendStatsDTO(BaseDTO):
    """Deterministic glycemic summary over a 7, 14, or 30-day window (no dosing advice)."""

    condition_case_id: UUID
    window_days: int
    as_of: UTCDateTime
    reading_count: int = Field(ge=0)
    min_mg_dl: float | None = None
    max_mg_dl: float | None = None
    avg_mg_dl: float | None = None
    min_mmol_l: float | None = None
    max_mmol_l: float | None = None
    avg_mmol_l: float | None = None
    target_min_mg_dl: float | None = None
    target_max_mg_dl: float | None = None
    in_range_count: int = Field(ge=0, default=0)
    below_range_count: int = Field(ge=0, default=0)
    above_range_count: int = Field(ge=0, default=0)
    latest_reading: GlucoseReadingDTO | None = None


class GlucoseReadingListResponse(PaginatedResponse[GlucoseReadingDTO]):
    """Paginated glucose readings paired with deterministic window trend stats."""

    trends: GlucoseTrendStatsDTO


# --------------------------------------------------------------------------------------------
# HbA1c lab records
# --------------------------------------------------------------------------------------------


class HbA1cRecordCreate(_StrictInput):
    value_percent: float = Field(gt=0.0, le=MAX_HBA1C_PERCENT)
    test_date: date
    source_document_id: UUID | None = None
    observation_id: UUID | None = None

    @field_validator("test_date")
    @classmethod
    def _test_date_not_future(cls, value: date) -> date:
        if value > utc_now().date():
            raise ValueError("test_date cannot be in the future.")
        return value


class HbA1cRecordDTO(BaseDTO):
    id: UUID
    condition_case_id: UUID
    patient_id: UUID
    value_percent: float
    test_date: date
    source_document_id: UUID | None
    observation_id: UUID | None
    verification_status: VerificationStatus
    recorded_by_user_id: UUID
    recorded_by_role: ActorRole
    created_at: UTCDateTime


# --------------------------------------------------------------------------------------------
# Symptoms & follow-ups
# --------------------------------------------------------------------------------------------


class DiabetesSymptomReportCreate(_StrictInput):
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


class DiabetesSymptomReportDTO(BaseDTO):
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


class DiabetesFollowUpCreate(_StrictInput):
    due_date: date
    outstanding_test: str = Field(min_length=1, max_length=200)
    pending_result: bool = True
    assigned_clinician_id: UUID | None = None
    care_task_id: UUID | None = None


class DiabetesFollowUpDTO(BaseDTO):
    id: UUID
    condition_case_id: UUID
    patient_id: UUID
    due_date: date
    outstanding_test: str
    pending_result: bool
    assigned_clinician_id: UUID
    care_task_id: UUID | None
    created_at: UTCDateTime
    updated_at: UTCDateTime


# --------------------------------------------------------------------------------------------
# DiabetesServiceProtocol summary DTO (consumed by Member 6 AI & Member 4 workspaces)
# --------------------------------------------------------------------------------------------


class DiabetesSummaryDTO(BaseDTO):
    """Permission-agnostic summary. Callers MUST authorize `DataCategory.DIABETES` first."""

    condition_case_id: UUID
    patient_id: UUID
    case_status: ConditionCaseStatus
    profile_status: Literal["recorded", "pending"]
    profile: DiabetesProfileDTO | None
    trends_14d: GlucoseTrendStatsDTO
    latest_hba1c: HbA1cRecordDTO | None
    pending_follow_ups: int
    recent_symptom_reports: list[DiabetesSymptomReportDTO]
    generated_at: UTCDateTime
