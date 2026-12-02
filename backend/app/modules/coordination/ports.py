"""Consumer-side ports for upstream services the Coordination module depends on.

These Protocols describe ONLY what `coordination` needs from Member 2's `patient_core`. The real
`PatientCoreServiceProtocol` is not merged yet, so `coordination/mocks.py` provides a
`MOCK_ADAPTER`.

Integration TODO (Phase 4): once `app.modules.patient_core.interfaces` exists, add a thin adapter
implementing this port in `coordination/dependencies.py` and delete the mock.
"""

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class PatientCorePort(Protocol):
    """What `coordination` consumes from Member 2's `PatientCoreService`."""

    def patient_exists(self, patient_id: UUID) -> bool:
        """Return True when `patient_id` is a known `patient_core.patients.id`."""

    def get_patient_user_id(self, patient_id: UUID) -> UUID | None:
        """Return the linked login `user_id` (None for an unclaimed provisional patient)."""
