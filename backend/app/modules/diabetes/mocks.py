"""MOCK_ADAPTER implementations for isolated unit tests and local dev fallback.

!!! These are NOT real integrations (AGENTS.md rule 13). !!!

In the integrated application (`diabetes/dependencies.py`), `ConditionRegistryAdapter` and
`PatientCoreAdapter` wrap the real Member 1 (`ConditionRegistryService`) and Member 2
(`PatientCoreService`) implementations. These local `MOCK_ADAPTER` classes allow standalone
unit and RBAC tests to run without touching `condition_registry/` or `patient_core/`.
"""

from uuid import UUID

from app.modules.diabetes.ports import ConditionCaseRef
from app.shared.enums import ConditionCaseStatus, ConditionModuleType
from app.shared.ids import new_uuid
from app.shared.time import utc_now

MOCK_ADAPTER = True


class MockConditionRegistryService:
    """MOCK_ADAPTER: in-memory `ConditionCase` directory implementing `ConditionRegistryPort`."""

    is_mock_adapter = MOCK_ADAPTER

    def __init__(self) -> None:
        self._cases: dict[UUID, ConditionCaseRef] = {}

    def register_case(
        self,
        *,
        patient_id: UUID,
        module_type: ConditionModuleType = ConditionModuleType.DIABETES,
        status: ConditionCaseStatus = ConditionCaseStatus.ACTIVE,
        lead_clinician_id: UUID | None = None,
        lead_org_id: UUID | None = None,
        case_id: UUID | None = None,
    ) -> ConditionCaseRef:
        case = ConditionCaseRef(
            id=case_id or new_uuid(),
            patient_id=patient_id,
            module_type=module_type,
            status=status,
            lead_clinician_id=lead_clinician_id,
            lead_org_id=lead_org_id,
            opened_at=utc_now(),
        )
        self._cases[case.id] = case
        return case

    def set_status(self, case_id: UUID, status: ConditionCaseStatus) -> None:
        self._cases[case_id] = self._cases[case_id].model_copy(update={"status": status})

    def get_condition_case(self, condition_case_id: UUID) -> ConditionCaseRef | None:
        return self._cases.get(condition_case_id)


class MockPatientCoreService:
    """MOCK_ADAPTER: treats every patient as existing unless explicitly marked unknown."""

    is_mock_adapter = MOCK_ADAPTER

    def __init__(self) -> None:
        self._unknown: set[UUID] = set()

    def mark_unknown(self, patient_id: UUID) -> None:
        self._unknown.add(patient_id)

    def patient_exists(self, patient_id: UUID) -> bool:
        return patient_id not in self._unknown


_default_registry = MockConditionRegistryService()
_default_patient_core = MockPatientCoreService()


def get_mock_condition_registry() -> MockConditionRegistryService:
    """Process-wide MOCK_ADAPTER registry (standalone test / fallback use only)."""
    return _default_registry


def get_mock_patient_core() -> MockPatientCoreService:
    """Process-wide MOCK_ADAPTER patient core (standalone test / fallback use only)."""
    return _default_patient_core
