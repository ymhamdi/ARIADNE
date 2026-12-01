"""Canonical DomainEvent envelope matching docs/contracts/event-contracts.md."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.shared.enums import ActorRole
from app.shared.ids import new_uuid
from app.shared.time import utc_now


class DomainEvent(BaseModel):
    event_id: UUID = Field(default_factory=new_uuid)
    event_name: str
    event_version: str = "1.0"
    occurred_at: datetime = Field(default_factory=utc_now)
    producer_module: str
    actor_user_id: UUID | None = None
    actor_role: ActorRole | None = None
    patient_id: UUID | None = None
    correlation_id: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)
