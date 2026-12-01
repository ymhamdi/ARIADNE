"""Shared Pydantic base schemas, provenance DTOs, pagination, and actor context."""

from datetime import datetime
from typing import Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    DataCategory,
    ProvenanceSourceType,
    VerificationStatus,
)

T = TypeVar("T")


class BaseDTO(BaseModel):
    """Base Pydantic DTO configured for SQLAlchemy ORM attributes."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class SourceReferenceDTO(BaseDTO):
    document_id: UUID
    page_number: int | None = None
    section: str | None = None
    text_span: str | None = None


class ProvenanceMetadata(BaseDTO):
    recorded_by_user_id: UUID
    recorded_by_role: ActorRole
    organization_id: UUID | None = None
    source_type: ProvenanceSourceType
    source_id: UUID | None = None
    source_reference: SourceReferenceDTO | None = None
    verification_status: VerificationStatus
    data_category: DataCategory
    created_at: datetime
    updated_at: datetime
    effective_at: datetime | None = None


class PaginatedResponse(BaseDTO, Generic[T]):
    items: list[T]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)
    has_more: bool


class ActorContext(BaseDTO):
    """Verified caller identity and active workspace context."""

    user_id: UUID
    active_role: ActorRole
    organization_id: UUID | None = None
    purpose: AccessPurpose
    request_id: str


class PermissionDecision(BaseDTO):
    allowed: bool
    allowed_categories: set[DataCategory] = Field(default_factory=set)
    permitted_actions: set[str] = Field(default_factory=set)
    reason: str | None = None


class HealthResponse(BaseDTO):
    status: str
    service: str
    database: str
    timestamp: datetime
