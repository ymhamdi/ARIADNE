"""Service interface protocol for append-only auditing."""

from typing import Protocol
from uuid import UUID

from app.modules.audit.schemas import AuditEventCreate, AuditEventDTO


class AuditServiceProtocol(Protocol):
    """Cross-module interface for recording and reading audit events."""

    def record_event(self, payload: AuditEventCreate) -> UUID:
        """Persist an immutable AuditEvent and return its UUID."""

    def list_patient_history(
        self,
        patient_id: UUID,
        *,
        limit: int = 20,
        offset: int = 0,
        actor_filter_user_id: UUID | None = None,
        exclude_actor_user_id: UUID | None = None,
    ) -> tuple[list[AuditEventDTO], int]:
        """List audit events for a patient, optionally only by one actor or without one actor."""
