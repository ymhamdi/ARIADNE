"""Real adapters from coordination's consumer ports to teammates' published interfaces.

`PatientCoreAdapter` implements `ports.PatientCorePort` over Member 2's
`PatientCoreServiceProtocol` (`app.modules.patient_core.interfaces`). Only the interface is
used here — never `patient_core.models` (boundary rule 1).
"""

from uuid import UUID

from app.modules.patient_core.interfaces import PatientCoreServiceProtocol


class PatientCoreAdapter:
    """Coordination's view of a patient: does it exist, and which login (if any) owns it."""

    is_mock_adapter = False

    def __init__(self, service: PatientCoreServiceProtocol) -> None:
        self._service = service

    def patient_exists(self, patient_id: UUID) -> bool:
        return self._service.patient_exists(patient_id)

    def get_patient_user_id(self, patient_id: UUID) -> UUID | None:
        # None for an unclaimed provisional patient: no reminders, no self-access yet.
        return self._service.get_patient_owner_user_id(patient_id)
