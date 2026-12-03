"""MOCK_ADAPTER implementations of upstream services that are not merged yet.

!!! These are NOT real integrations (AGENTS.md rule 13). !!!

`MockPatientCoreService` is a test double for Member 2's `PatientCoreService` (production uses
`adapters.PatientCoreAdapter`). It follows the Phase 2 identity rule (`patient_id == user_id`).
Only synthetic identifiers may be registered here.
"""

from uuid import UUID

MOCK_ADAPTER = True


class MockPatientCoreService:
    """MOCK_ADAPTER: every patient exists unless marked unknown; patient_id doubles as user_id."""

    is_mock_adapter = MOCK_ADAPTER

    def __init__(self) -> None:
        self._unknown: set[UUID] = set()
        self._unclaimed: set[UUID] = set()

    def mark_unknown(self, patient_id: UUID) -> None:
        self._unknown.add(patient_id)

    def mark_unclaimed(self, patient_id: UUID) -> None:
        """Simulate a clinic-registered provisional patient with no login yet."""
        self._unclaimed.add(patient_id)

    def patient_exists(self, patient_id: UUID) -> bool:
        return patient_id not in self._unknown

    def get_patient_user_id(self, patient_id: UUID) -> UUID | None:
        if patient_id in self._unknown or patient_id in self._unclaimed:
            return None
        return patient_id


_default_patient_core = MockPatientCoreService()


def get_mock_patient_core() -> MockPatientCoreService:
    """Process-wide MOCK_ADAPTER patient core (local dev only)."""
    return _default_patient_core
