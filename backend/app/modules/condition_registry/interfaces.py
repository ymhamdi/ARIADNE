"""Service interface protocol for `condition_registry` consumed by M4, M5, M6, M7."""

from typing import Protocol
from uuid import UUID

from app.modules.condition_registry.schemas import ConditionCaseCreate, ConditionCaseDTO
from app.shared.enums import ConditionCaseStatus
from app.shared.schemas import ActorContext


class ConditionRegistryServiceProtocol(Protocol):
    """Cross-module service boundary for activating and reading condition cases."""

    def list_patient_cases(
        self,
        patient_id: UUID,
        *,
        statuses: set[ConditionCaseStatus] | None = None,
    ) -> list[ConditionCaseDTO]:
        """List condition cases registered for a patient."""

    def get_case(self, case_id: UUID) -> ConditionCaseDTO | None:
        """Fetch a single ConditionCase by ID."""

    def activate_case(
        self,
        patient_id: UUID,
        payload: ConditionCaseCreate,
        *,
        actor: ActorContext,
    ) -> ConditionCaseDTO:
        """Activate a condition case (`cancer` or `diabetes`) for a patient."""

    def update_case_status(
        self,
        case_id: UUID,
        status: ConditionCaseStatus,
        *,
        actor: ActorContext,
    ) -> ConditionCaseDTO:
        """Transition a condition case status (`active`, `remission`, `inactive`, `closed`)."""
