"""Consumer-side ports for upstream services the Cancer module depends on.

These Protocols describe ONLY what `cancer` needs from teammates' modules. They mirror the
documented contracts (data-dictionary.md §6 `ConditionCase`, assignment §5 dependencies) because
the real `ConditionRegistryServiceProtocol` (Member 1) and `PatientCoreServiceProtocol`
(Member 2) are not merged yet.

Integration TODO (Phase 4): once `app.modules.condition_registry.interfaces` and
`app.modules.patient_core.interfaces` exist, provide thin adapters implementing these ports in
`cancer/dependencies.py` and delete the `MOCK_ADAPTER`s from `cancer/mocks.py`.
"""

from datetime import datetime
from typing import Protocol, runtime_checkable
from uuid import UUID

from app.shared.enums import ConditionCaseStatus, ConditionModuleType
from app.shared.schemas import BaseDTO


class ConditionCaseRef(BaseDTO):
    """Read-only view of a registry `ConditionCase` (data-dictionary.md §6)."""

    id: UUID
    patient_id: UUID
    module_type: ConditionModuleType
    status: ConditionCaseStatus
    lead_clinician_id: UUID | None = None
    lead_org_id: UUID | None = None
    opened_at: datetime
    closed_at: datetime | None = None


@runtime_checkable
class ConditionRegistryPort(Protocol):
    """What `cancer` consumes from Member 1's `ConditionRegistryService`."""

    def get_condition_case(self, condition_case_id: UUID) -> ConditionCaseRef | None:
        """Return the registry case, or None if it does not exist."""


@runtime_checkable
class PatientCorePort(Protocol):
    """What `cancer` consumes from Member 2's `PatientCoreService`."""

    def patient_exists(self, patient_id: UUID) -> bool:
        """Return True when `patient_id` is a known `patient_core.patients.id`."""
