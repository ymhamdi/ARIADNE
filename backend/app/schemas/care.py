"""Care continuity: consultations, care plans, appointments, reminders, timeline."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.models.enums import (
    AppointmentKind,
    AppointmentStatus,
    CarePlanStatus,
    ConsultationStatus,
    RecordSource,
    Role,
)
from app.schemas.common import ClientDateTime, OptionalSpecialtyCode, OptionalText, ORMModel, Title

Provider = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Instructions = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class ConsultationOut(ORMModel):
    id: int
    patient_id: int
    doctor_id: int | None
    doctor_name: str | None
    center_id: int | None
    center_name: str | None
    provider_name: str | None
    specialty_code: str | None
    consulted_at: datetime
    reason: str | None
    notes: str | None
    outcome_summary: str | None
    status: ConsultationStatus
    source: RecordSource
    is_simulated: bool
    document_ids: list[int]
    created_at: datetime
    updated_at: datetime


class ConsultationCreate(BaseModel):
    consulted_at: ClientDateTime
    provider_name: Provider | None = None
    specialty_code: OptionalSpecialtyCode = None
    center_id: int | None = None
    reason: OptionalText = None
    notes: OptionalText = None
    outcome_summary: OptionalText = None
    status: ConsultationStatus = ConsultationStatus.done


class ConsultationUpdate(BaseModel):
    """PATCH semantics."""

    consulted_at: ClientDateTime | None = None
    provider_name: Provider | None = None
    specialty_code: OptionalSpecialtyCode = None
    center_id: int | None = None
    reason: OptionalText = None
    notes: OptionalText = None
    outcome_summary: OptionalText = None
    status: ConsultationStatus | None = None


class CarePlanOut(ORMModel):
    id: int
    patient_id: int
    consultation_id: int | None
    author_id: int | None
    author_name: str
    author_role: Role
    title: str
    instructions: str
    follow_up_date: date | None
    status: CarePlanStatus
    created_at: datetime
    updated_at: datetime


class CarePlanCreate(BaseModel):
    title: Title
    instructions: Instructions
    follow_up_date: date | None = None
    consultation_id: int | None = None
    status: CarePlanStatus = CarePlanStatus.active


class CarePlanUpdate(BaseModel):
    """PATCH semantics (patients may only change ``status`` of clinician-authored items)."""

    title: Title | None = None
    instructions: Instructions | None = None
    follow_up_date: date | None = None
    consultation_id: int | None = None
    status: CarePlanStatus | None = None


class AppointmentOut(ORMModel):
    id: int
    patient_id: int
    care_plan_id: int | None
    center_id: int | None
    center_name: str | None
    provider_name: str | None
    specialty_code: str | None
    scheduled_at: datetime
    status: AppointmentStatus
    kind: AppointmentKind
    notes: str | None
    created_at: datetime
    updated_at: datetime


class AppointmentCreate(BaseModel):
    scheduled_at: ClientDateTime
    provider_name: Provider | None = None
    center_id: int | None = None
    specialty_code: OptionalSpecialtyCode = None
    care_plan_id: int | None = None
    notes: OptionalText = None
    status: AppointmentStatus = AppointmentStatus.planned


class AppointmentUpdate(BaseModel):
    """PATCH semantics."""

    scheduled_at: ClientDateTime | None = None
    provider_name: Provider | None = None
    center_id: int | None = None
    specialty_code: OptionalSpecialtyCode = None
    care_plan_id: int | None = None
    notes: OptionalText = None
    status: AppointmentStatus | None = None


class ReminderOut(ORMModel):
    id: int
    title: str
    remind_at: datetime
    appointment_id: int | None
    care_plan_id: int | None
    is_done: bool
    created_at: datetime
    updated_at: datetime


class ReminderCreate(BaseModel):
    title: Title
    remind_at: ClientDateTime
    appointment_id: int | None = None
    care_plan_id: int | None = None


class ReminderUpdate(BaseModel):
    """PATCH semantics."""

    title: Title | None = None
    remind_at: ClientDateTime | None = None
    appointment_id: int | None = None
    care_plan_id: int | None = None
    is_done: bool | None = None


class TimelineEvent(BaseModel):
    type: Literal["consultation", "follow_up", "appointment", "reminder", "document"]
    id: int
    date: datetime
    title: str
    subtitle: str | None = None
    status: str | None = None
    origin: Literal["patient", "clinician", "simulated"]


class FollowUpOut(BaseModel):
    consultations: list[ConsultationOut]
    care_plans: list[CarePlanOut]
    appointments: list[AppointmentOut]
