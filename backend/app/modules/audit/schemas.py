"""Pydantic schemas for audit events."""

from datetime import datetime
from typing import Any
from uuid import UUID

from app.shared.enums import AccessPurpose, ActorRole, AuditOutcome
from app.shared.schemas import BaseDTO


class AuditEventCreate(BaseDTO):
    actor_user_id: UUID | None = None
    actor_role: ActorRole | None = None
    organization_id: UUID | None = None
    patient_id: UUID | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    purpose: AccessPurpose | None = None
    outcome: AuditOutcome
    request_id: str
    metadata_json: dict[str, Any] | None = None


class AuditEventDTO(BaseDTO):
    id: UUID
    actor_user_id: UUID | None
    actor_role: str | None
    organization_id: UUID | None
    patient_id: UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    purpose: str | None
    outcome: str
    request_id: str
    metadata_json: dict[str, Any] | None
    created_at: datetime
