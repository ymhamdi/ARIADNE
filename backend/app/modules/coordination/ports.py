"""Consumer-side ports for upstream services the Coordination module depends on.

These Protocols describe ONLY what `coordination` needs from Member 2's `patient_core`.
Production wiring: `coordination/adapters.py::PatientCoreAdapter` over the real
`PatientCoreServiceProtocol`. Tests may still use `coordination/mocks.py`.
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
