"""Real adapters from the Workspaces BFF ports to teammates' published interfaces.

`PatientCoreDirectoryAdapter` implements `PatientDirectoryPort` over Member 2's
`PatientCoreServiceProtocol`. The BFF has already decided which categories the clinician may
see; each call here asks Member 2 for exactly one category so nothing else is loaded.
"""

from uuid import UUID

from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.modules.workspaces.ports import (
    AllergyRef,
    PatientProfileRef,
    TimelineItemRef,
)
from app.shared.enums import DataCategory


class PatientCoreDirectoryAdapter:
    is_mock_adapter = False

    def __init__(self, service: PatientCoreServiceProtocol) -> None:
        self._service = service

    def patient_exists(self, patient_id: UUID) -> bool:
        return self._service.patient_exists(patient_id)

    def get_profile(self, patient_id: UUID) -> PatientProfileRef | None:
        profile = self._service.get_patient_summary(patient_id, {DataCategory.PROFILE}).profile
        if profile is None:
            return None
        return PatientProfileRef(
            patient_id=patient_id,
            display_name=f"{profile.first_name} {profile.last_name}".strip(),
            date_of_birth=profile.date_of_birth,
            sex=profile.sex_at_birth,
            city=None,  # not part of Member 2's PatientProfile
        )

    def list_allergies(self, patient_id: UUID) -> list[AllergyRef]:
        summary = self._service.get_patient_summary(patient_id, {DataCategory.ALLERGIES})
        return [
            AllergyRef(
                substance=a.substance,
                reaction=a.reaction,
                severity=a.severity,
                verification_status=a.provenance.verification_status,
            )
            for a in summary.allergies
        ]

    def list_recent_timeline(
        self, patient_id: UUID, *, categories: set[DataCategory], limit: int
    ) -> list[TimelineItemRef]:
        page = self._service.get_timeline(patient_id, categories, limit=limit)
        return [
            TimelineItemRef(
                occurred_at=event.event_time,
                category=event.data_category,
                title=event.title,
                verification_status=event.verification_status,
            )
            for event in page.items
        ]
