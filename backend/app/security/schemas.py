"""Pydantic schemas for authentication, user identity, and access grants."""

from datetime import datetime
from uuid import UUID

from pydantic import Field, model_validator

from app.modules.organizations.schemas import OrganizationMembershipDTO
from app.shared.enums import AccessPurpose, ActorRole, DataCategory, GrantStatus, GrantType
from app.shared.schemas import BaseDTO


class UserRegisterRequest(BaseDTO):
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=2, max_length=120)

    @model_validator(mode="after")
    def validate_contact(self) -> "UserRegisterRequest":
        if not self.email and not self.phone:
            raise ValueError("Either email or phone must be provided.")
        return self


class LoginRequest(BaseDTO):
    email_or_phone: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenRequest(BaseDTO):
    refresh_token: str = Field(min_length=16)


class UserDTO(BaseDTO):
    id: UUID
    email: str | None
    phone: str | None
    display_name: str
    account_status: str
    created_at: datetime


class AuthSessionDTO(BaseDTO):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserDTO
    memberships: list[OrganizationMembershipDTO] = Field(default_factory=list)


class MeResponseDTO(BaseDTO):
    user: UserDTO
    memberships: list[OrganizationMembershipDTO] = Field(default_factory=list)


class AccessGrantCreate(BaseDTO):
    grantee_user_id: UUID | None = None
    grantee_org_id: UUID | None = None
    grant_type: GrantType
    permitted_actions: list[str] = Field(min_length=1)
    data_categories: list[DataCategory] = Field(min_length=1)
    purpose: AccessPurpose
    valid_from: datetime | None = None
    valid_until: datetime | None = None

    @model_validator(mode="after")
    def validate_grantee(self) -> "AccessGrantCreate":
        if self.grantee_user_id is None and self.grantee_org_id is None:
            raise ValueError("Either grantee_user_id or grantee_org_id must be specified.")
        return self


class AccessGrantDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    grantee_user_id: UUID | None
    grantee_org_id: UUID | None
    grant_type: GrantType
    permitted_actions: list[str]
    data_categories: list[DataCategory]
    purpose: AccessPurpose
    valid_from: datetime
    valid_until: datetime | None
    status: GrantStatus
    created_by_user_id: UUID
    created_at: datetime
    revoked_at: datetime | None = None


class WorkspaceContextHeader(BaseDTO):
    active_role: ActorRole
    organization_id: UUID | None = None
    purpose: AccessPurpose
