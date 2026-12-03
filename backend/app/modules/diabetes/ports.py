"""Consumer-side ports and service adapters for `condition_registry` and `patient_core`.

The `diabetes` module never imports SQLAlchemy ORM models from `condition_registry` or
`patient_core`; it communicates strictly through these Protocol ports and service interfaces.
"""

from datetime import datetime
from typing import Protocol, runtime_checkable
from uuid import UUID

from app.modules.condition_registry.interfaces import ConditionRegistryServiceProtocol
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.shared.enums import ConditionCaseStatus, ConditionModuleType
from app.shared.schemas import BaseDTO


class ConditionCaseRef(BaseDTO):
    """Read-only view of a registry `ConditionCase` (data-dictionary.md section 6)."""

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
    """What `diabetes` consumes from Member 1's `ConditionRegistryService`."""

    def get_condition_case(self, condition_case_id: UUID) -> ConditionCaseRef | None:
        """Return the registry case, or None if it does not exist."""


@runtime_checkable
class PatientCorePort(Protocol):
    """What `diabetes` consumes from Member 2's `PatientCoreService`."""

    def patient_exists(self, patient_id: UUID) -> bool:
        """Return True when `patient_id` is a known `patient_core.patients.id`."""


class ConditionRegistryAdapter:
    """Thin adapter over Member 1's `ConditionRegistryServiceProtocol`."""

    def __init__(self, service: ConditionRegistryServiceProtocol) -> None:
        self._service = service

    def get_condition_case(self, condition_case_id: UUID) -> ConditionCaseRef | None:
        dto = self._service.get_case(condition_case_id)
        if dto is None:
            return None
        return ConditionCaseRef(
            id=dto.id,
            patient_id=dto.patient_id,
            module_type=dto.module_type,
            status=dto.status,
            lead_clinician_id=dto.lead_clinician_id,
            lead_org_id=dto.lead_org_id,
            opened_at=dto.opened_at,
            closed_at=dto.closed_at,
        )


class PatientCoreAdapter:
    """Thin adapter over Member 2's `PatientCoreServiceProtocol`."""

    def __init__(self, service: PatientCoreServiceProtocol) -> None:
        self._service = service

    def patient_exists(self, patient_id: UUID) -> bool:
        return self._service.patient_exists(patient_id)
