"""Administration and audit."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, StringConstraints

from app.models.enums import AIKind, AuditOutcome, Role
from app.schemas.common import ORMModel


class AuditLogOut(ORMModel):
    id: int
    created_at: datetime
    actor_id: int | None
    actor_name: str | None
    actor_role: Role | None
    action: str
    resource_type: str | None
    resource_id: int | None
    patient_id: int | None
    outcome: AuditOutcome
    details: dict[str, Any] | None


class UserActiveIn(BaseModel):
    is_active: bool


class DoctorVerificationIn(BaseModel):
    status: Literal["verified", "rejected"]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class AIKindStats(BaseModel):
    kind: AIKind
    ok: int
    failed: int
    avg_latency_ms: float | None


class AuditDay(BaseModel):
    date: date
    total: int
    denied: int


class AdminStats(BaseModel):
    users_by_role: dict[str, int]
    doctors_pending_verification: int
    centers_total: int
    centers_by_verification: dict[str, int]
    services_total: int
    documents_total: int
    active_grants: int
    ai_by_kind: list[AIKindStats]
    audit_last_7_days: list[AuditDay]
    generated_at: datetime
