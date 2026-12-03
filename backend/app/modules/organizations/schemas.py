"""Pydantic schemas for organizations, memberships, and care-team assignments."""

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.shared.enums import ActorRole, DataCategory, OrganizationType
from app.shared.schemas import BaseDTO


class OrganizationCreate(BaseDTO):
    name: str = Field(min_length=2, max_length=200)
    org_type: OrganizationType
    license_ref: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)


class OrganizationDTO(BaseDTO):
    id: UUID
    name: str
    org_type: OrganizationType
    license_ref: str | None
    city: str | None
    status: str
    created_at: datetime


class OrganizationMembershipCreate(BaseDTO):
    user_id: UUID
    role: ActorRole


class OrganizationMembershipDTO(BaseDTO):
    id: UUID
    user_id: UUID
    display_name: str | None = None
    organization_id: UUID
    organization_name: str | None = None
    organization_type: OrganizationType | None = None
    role: ActorRole
    status: str
    joined_at: datetime


class CareTeamAssignmentCreate(BaseDTO):
    clinician_user_id: UUID
    organization_id: UUID
    relationship_role: str = Field(min_length=2, max_length=64)
    allowed_categories: list[DataCategory] = Field(min_length=1)
    end_at: datetime | None = None


class CareTeamMembershipDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    clinician_user_id: UUID
    organization_id: UUID
    relationship_role: str
    allowed_categories: list[DataCategory]
    status: str
    start_at: datetime
    end_at: datetime | None


class ClinicianPatientLinkDTO(BaseDTO):
    patient_id: UUID
    relationship_role: str
    since: datetime
