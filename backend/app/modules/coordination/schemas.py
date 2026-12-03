"""Pydantic DTOs for the Care Coordination API and service interface.

Every datetime leaves this module as timezone-aware UTC (SQLite drops tzinfo on read), so the
API always emits `...Z`/`+00:00` timestamps as required by docs/contracts/api-contracts.md.
"""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator

from app.modules.coordination.enums import (
    AppointmentChannel,
    AppointmentStatus,
    CarePlanStatus,
    CareTaskType,
    NotificationChannel,
    NotificationDeliveryStatus,
    ReferralStatus,
    TaskSourceModule,
    TestOrderStatus,
)
from app.shared.enums import ActorRole, CareTaskStatus, DataCategory
from app.shared.schemas import BaseDTO
from app.shared.time import ensure_utc


class _UtcDTO(BaseDTO):
    @field_validator("*", mode="after")
    @classmethod
    def _as_utc(cls, value: Any) -> Any:
        return ensure_utc(value) if isinstance(value, datetime) else value


class _AuthoredDTO(_UtcDTO):
    created_by_user_id: UUID
    created_by_role: ActorRole
    organization_id: UUID | None
    created_at: datetime
    updated_at: datetime


# --- Care plans ----------------------------------------------------------------------------


class CarePlanCreate(BaseDTO):
    title: str = Field(min_length=2, max_length=200)
    goal_summary: str = Field(min_length=2, max_length=4000)
    condition_case_id: UUID | None = None
    start_date: date | None = None
    review_date: date | None = None

    @model_validator(mode="after")
    def _review_after_start(self) -> "CarePlanCreate":
        if self.start_date and self.review_date and self.review_date < self.start_date:
            raise ValueError("review_date must be on or after start_date.")
        return self


class CarePlanDTO(_AuthoredDTO):
    id: UUID
    patient_id: UUID
    condition_case_id: UUID | None
    title: str
    goal_summary: str
    status: CarePlanStatus
    start_date: date
    review_date: date | None


# --- Care tasks ----------------------------------------------------------------------------


class CareTaskCreate(BaseDTO):
    title: str = Field(min_length=2, max_length=200)
    task_type: CareTaskType = CareTaskType.FOLLOW_UP_VISIT
    description: str | None = Field(default=None, max_length=4000)
    due_at: AwareDatetime | None = None
    assigned_to_user_id: UUID | None = None
    care_plan_id: UUID | None = None
    condition_case_id: UUID | None = None


class CareTaskUpdate(BaseDTO):
    """PATCH body. `due_at` may only be changed by a clinician (re-scheduling)."""

    status: CareTaskStatus | None = None
    status_note: str | None = Field(default=None, max_length=500)
    due_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "CareTaskUpdate":
        if self.status is None and self.due_at is None and self.status_note is None:
            raise ValueError("Provide at least one of status, due_at or status_note.")
        return self


class FollowUpTaskRequest(BaseDTO):
    """Input of `CoordinationServiceProtocol.create_care_task_from_followup` (Members 5 & 7)."""

    patient_id: UUID
    source_module: TaskSourceModule
    source_id: UUID
    title: str = Field(min_length=2, max_length=200)
    task_type: CareTaskType = CareTaskType.FOLLOW_UP_VISIT
    description: str | None = Field(default=None, max_length=4000)
    due_at: AwareDatetime | None = None
    assigned_to_user_id: UUID | None = None
    condition_case_id: UUID | None = None

    @field_validator("source_module")
    @classmethod
    def _not_manual(cls, value: TaskSourceModule) -> TaskSourceModule:
        if value == TaskSourceModule.MANUAL:
            raise ValueError("Follow-up tasks must name the producing module.")
        return value


class CareTaskDTO(_AuthoredDTO):
    id: UUID
    patient_id: UUID
    care_plan_id: UUID | None
    condition_case_id: UUID | None
    task_type: CareTaskType
    title: str
    description: str | None
    due_at: datetime | None
    assigned_to_user_id: UUID | None
    status: CareTaskStatus
    status_note: str | None
    status_changed_at: datetime | None
    status_changed_by_user_id: UUID | None
    completed_at: datetime | None
    source_module: TaskSourceModule
    source_id: UUID | None


class CareTaskSummaryDTO(_UtcDTO):
    """Minimal open-task view for AI consultation prep and coordination flags (Member 6).

    Field names match the contract Member 6 coded against (`app/ai/adapters/interfaces.py`), so
    their mirror Protocol can be replaced by an import of this module's interface. No
    description, notes or authorship: only what a cited "follow-up pending" flag needs.
    """

    care_task_id: UUID
    title: str
    status: CareTaskStatus
    due_at: datetime | None = None
    condition_case_id: UUID | None = None
    data_category: DataCategory = DataCategory.CARE_TASKS


# --- Appointments --------------------------------------------------------------------------


class AppointmentCreate(BaseDTO):
    start_at: AwareDatetime
    duration_minutes: int = Field(default=30, ge=5, le=480)
    channel: AppointmentChannel = AppointmentChannel.IN_PERSON
    location: str | None = Field(default=None, max_length=200)
    reason: str | None = Field(default=None, max_length=300)
    clinician_user_id: UUID | None = None
    condition_case_id: UUID | None = None

    @model_validator(mode="after")
    def _in_person_needs_location(self) -> "AppointmentCreate":
        if self.channel == AppointmentChannel.IN_PERSON and not self.location:
            raise ValueError("In-person appointments need a location.")
        return self


class AppointmentDTO(_AuthoredDTO):
    id: UUID
    patient_id: UUID
    clinician_user_id: UUID | None
    condition_case_id: UUID | None
    start_at: datetime
    duration_minutes: int
    channel: AppointmentChannel
    location: str | None
    reason: str | None
    status: AppointmentStatus


# --- Referrals -----------------------------------------------------------------------------


class ReferralCreate(BaseDTO):
    target_specialty: str = Field(min_length=2, max_length=100)
    reason: str = Field(min_length=2, max_length=4000)
    destination_org_id: UUID | None = None
    condition_case_id: UUID | None = None
    # When set, a linked `referral_follow_up` CareTask is created in the same transaction.
    follow_up_due_at: AwareDatetime | None = None


class ReferralDTO(_AuthoredDTO):
    id: UUID
    patient_id: UUID
    referring_clinician_id: UUID
    target_specialty: str
    destination_org_id: UUID | None
    condition_case_id: UUID | None
    reason: str
    status: ReferralStatus
    follow_up_task_id: UUID | None


# --- Test orders & notifications (service interface only, no REST yet) ----------------------


class TestOrderCreate(BaseDTO):
    __test__ = False

    test_name: str = Field(min_length=2, max_length=200)
    due_at: AwareDatetime | None = None


class TestOrderDTO(_AuthoredDTO):
    __test__ = False

    id: UUID
    patient_id: UUID
    requested_by_user_id: UUID
    test_name: str
    requested_at: datetime
    status: TestOrderStatus
    result_document_id: UUID | None
    care_task_id: UUID | None


class NotificationDTO(_UtcDTO):
    id: UUID
    recipient_user_id: UUID
    patient_id: UUID
    channel: NotificationChannel
    template_key: str
    payload_json: dict[str, Any]
    scheduled_at: datetime
    delivery_status: NotificationDeliveryStatus
    created_at: datetime
