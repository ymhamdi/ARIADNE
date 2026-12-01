"""MOCK_ADAPTER implementations of upstream services that are not merged yet.

!!! These are NOT real integrations (AGENTS.md rule 13). !!!

- `MockConditionRegistryService` stands in for Member 1's `ConditionRegistryService`.
  Cases must be registered explicitly (tests / local dev seeding); the real
  `POST /api/v1/patients/{patient_id}/condition-cases` endpoint belongs to Member 1 and is
  deliberately NOT implemented here.
- `MockPatientCoreService` stands in for Member 2's `PatientCoreService`.

Only synthetic identifiers may be registered in these adapters.
"""

from uuid import UUID

from app.modules.cancer.ports import ConditionCaseRef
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
        module_type: ConditionModuleType = ConditionModuleType.CANCER,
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
    """Process-wide MOCK_ADAPTER registry (local dev only)."""
    return _default_registry


def get_mock_patient_core() -> MockPatientCoreService:
    """Process-wide MOCK_ADAPTER patient core (local dev only)."""
    return _default_patient_core
