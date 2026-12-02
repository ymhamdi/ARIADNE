"""Public service interface of the Care Coordination module.

Consumers: Member 5 (`cancer`) and Member 7 (`diabetes`) sync follow-ups into care tasks;
Member 6 (`ai`) reads open / `status_unknown` tasks for consultation prep and coordination flags;
Member 4's own `workspaces` BFF composes them into the doctor brief.

Other modules MUST depend on this Protocol and its DTOs only — never on `coordination.models`.

Authorization precondition: these system-level methods do NOT evaluate the caller's permissions.
Callers must first obtain a `PolicyEngine.authorize(...)` decision covering
`DataCategory.CARE_TASKS` (tasks) or `DataCategory.APPOINTMENTS` (appointments) for `patient_id`,
and must never call them on behalf of a pharmacist.
"""

from datetime import datetime
from typing import Protocol, runtime_checkable
from uuid import UUID

from app.modules.coordination.schemas import (
    AppointmentDTO,
    CareTaskDTO,
    FollowUpTaskRequest,
    TestOrderDTO,
)
from app.shared.enums import CareTaskStatus
from app.shared.schemas import ActorContext


@runtime_checkable
class CoordinationServiceProtocol(Protocol):
    def list_patient_care_tasks(
        self,
        patient_id: UUID,
        *,
        statuses: set[CareTaskStatus] | None = None,
        limit: int = 100,
    ) -> list[CareTaskDTO]:
        """Return the patient's tasks, soonest due first (undated last).

        Overdue tasks are re-evaluated first, so the result never shows an overdue task as
        `pending`.
        """

    def create_care_task_from_followup(
        self,
        request: FollowUpTaskRequest,
        *,
        actor: ActorContext,
    ) -> CareTaskDTO:
        """Create (or return the existing) task for a condition-module follow-up.

        Idempotent on `(source_module, source_id)`: replaying the same follow-up returns the
        original task and emits no second `CareTaskCreated`. `actor` must be a clinician; it is
        recorded as the author and in the audit trail.
        """

    def detect_overdue_tasks(
        self,
        patient_id: UUID,
        *,
        now: datetime | None = None,
    ) -> list[CareTaskDTO]:
        """Move overdue `pending`/`in_progress` tasks to `status_unknown`.

        Returns every task of the patient currently in `status_unknown` (newly flagged and
        previously flagged). Never infers non-compliance: the note says the status is unknown.
        """

    def list_upcoming_appointments(
        self,
        patient_id: UUID,
        *,
        limit: int = 5,
    ) -> list[AppointmentDTO]:
        """Return future `scheduled`/`confirmed` appointments, soonest first."""

    def record_test_result(
        self,
        test_order_id: UUID,
        result_document_id: UUID,
        *,
        actor: ActorContext,
    ) -> TestOrderDTO:
        """Link an uploaded result document (Member 2 vault) to a test order and close its task."""
