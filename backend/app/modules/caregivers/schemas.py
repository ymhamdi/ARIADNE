"""Pydantic v2 schemas for `caregivers` invitations and delegated patient summaries."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.modules.coordination.schemas import AppointmentDTO, CareTaskDTO
from app.modules.patient_core.schemas import PatientSummaryDTO
from app.security.schemas import AccessGrantDTO
from app.shared.enums import DataCategory
from app.shared.schemas import BaseDTO
from app.shared.time import ensure_utc

CaregiverInvitationStatus = Literal["pending", "accepted", "expired", "revoked"]


class _UtcDTO(BaseDTO):
    @field_validator("*", mode="after")
    @classmethod
    def _normalize_utc(cls, value: Any) -> Any:
        return ensure_utc(value) if isinstance(value, datetime) else value


class CaregiverInvitationCreate(BaseDTO):
    invited_contact: str = Field(min_length=3, max_length=255)
    relationship_label: str | None = Field(default=None, max_length=80)
    requested_actions: list[str] = Field(min_length=1)
    requested_categories: list[str] = Field(min_length=1)
    valid_until: datetime | None = None
    invitation_ttl_hours: int = Field(default=168, ge=1, le=720)


class CaregiverInvitationDTO(_UtcDTO):
    id: UUID
    patient_id: UUID
    invited_by_user_id: UUID
    invited_contact: str
    relationship_label: str | None = None
    requested_actions: list[str]
    requested_categories: list[DataCategory]
    valid_until: datetime | None = None
    expires_at: datetime
    status: CaregiverInvitationStatus
    accepted_by_user_id: UUID | None = None
    accepted_at: datetime | None = None
    grant_id: UUID | None = None
    revoked_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CaregiverInvitationCreatedDTO(BaseDTO):
    invitation: CaregiverInvitationDTO
    invitation_token: str


class CaregiverInvitationAcceptResponseDTO(BaseDTO):
    invitation: CaregiverInvitationDTO
    grant: AccessGrantDTO


class CaregiverPatientLinkDTO(_UtcDTO):
    """One person who currently shares access with the signed-in caregiver. Initials only."""

    grant_id: UUID
    patient_id: UUID
    patient_initials: str | None = None
    relationship_label: str | None = None
    permitted_actions: list[str]
    data_categories: list[DataCategory]
    valid_until: datetime | None = None


class CaregiverPatientSummaryDTO(BaseDTO):
    patient_id: UUID
    patient_initials: str | None = None
    allowed_categories: list[DataCategory] = Field(default_factory=list)
    permitted_actions: list[str] = Field(default_factory=list)
    patient_summary: PatientSummaryDTO | None = None
    upcoming_appointments: list[AppointmentDTO] = Field(default_factory=list)
    care_tasks: list[CareTaskDTO] = Field(default_factory=list)
