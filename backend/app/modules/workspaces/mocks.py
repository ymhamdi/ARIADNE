"""MOCK_ADAPTER implementations of the services the Workspaces BFF composes.

!!! These are NOT real integrations (AGENTS.md rule 13). !!!

They hold synthetic records registered by tests or local seeding. The BFF reports every section
served from a mock in `DoctorPatientBriefDTO.mock_sections`, so the UI can label it.
Only synthetic data may be registered here (AGENTS.md rule 5).
"""

from collections import defaultdict
from uuid import UUID

from app.modules.workspaces.ports import (
    AllergyRef,
    CareTeamLinkRef,
    ConditionCaseRef,
    DispenseRecordRef,
    MedicationRef,
    PatientProfileRef,
    TimelineItemRef,
)
from app.shared.enums import DataCategory
from app.shared.time import ensure_utc

MOCK_ADAPTER = True


class MockPatientDirectory:
    """MOCK_ADAPTER for Member 2's PatientCoreService (profile, allergies, timeline)."""

    is_mock_adapter = MOCK_ADAPTER

    def __init__(self) -> None:
        self.profiles: dict[UUID, PatientProfileRef] = {}
        self.allergies: dict[UUID, list[AllergyRef]] = defaultdict(list)
        self.timeline: dict[UUID, list[TimelineItemRef]] = defaultdict(list)

    def patient_exists(self, patient_id: UUID) -> bool:
        return patient_id in self.profiles

    def get_profile(self, patient_id: UUID) -> PatientProfileRef | None:
        return self.profiles.get(patient_id)

    def list_allergies(self, patient_id: UUID) -> list[AllergyRef]:
        return list(self.allergies[patient_id])

    def list_recent_timeline(
        self, patient_id: UUID, *, categories: set[DataCategory], limit: int
    ) -> list[TimelineItemRef]:
        items = [i for i in self.timeline[patient_id] if i.category in categories]
        items.sort(key=lambda i: ensure_utc(i.occurred_at), reverse=True)
        return items[:limit]


class MockMedicationService:
    """MOCK_ADAPTER for Member 2's MedicationService."""

    is_mock_adapter = MOCK_ADAPTER

    def __init__(self) -> None:
        self.active: dict[UUID, list[MedicationRef]] = defaultdict(list)
        self.dispenses: dict[UUID, list[DispenseRecordRef]] = defaultdict(list)

    def list_active_medications(self, patient_id: UUID) -> list[MedicationRef]:
        return list(self.active[patient_id])

    def list_dispense_events_for_pharmacy(
        self, pharmacy_org_id: UUID, *, limit: int, offset: int
    ) -> tuple[list[DispenseRecordRef], int]:
        rows = sorted(
            self.dispenses[pharmacy_org_id],
            key=lambda r: ensure_utc(r.dispensed_at),
            reverse=True,
        )
        return rows[offset : offset + limit], len(rows)


class MockConditionRegistry:
    """MOCK_ADAPTER for Member 1's ConditionRegistryService."""

    is_mock_adapter = MOCK_ADAPTER

    def __init__(self) -> None:
        self.cases: dict[UUID, list[ConditionCaseRef]] = defaultdict(list)

    def list_condition_cases(self, patient_id: UUID) -> list[ConditionCaseRef]:
        return list(self.cases[patient_id])


class MockCareTeamDirectory:
    """MOCK_ADAPTER for the proposed `OrganizationService.list_clinician_patients` (Member 1)."""

    is_mock_adapter = MOCK_ADAPTER

    def __init__(self) -> None:
        self.links: dict[tuple[UUID, UUID], list[CareTeamLinkRef]] = defaultdict(list)

    def list_clinician_patients(
        self, clinician_user_id: UUID, organization_id: UUID
    ) -> list[CareTeamLinkRef]:
        return list(self.links[(clinician_user_id, organization_id)])


_directory = MockPatientDirectory()
_medication = MockMedicationService()
_conditions = MockConditionRegistry()
_care_team = MockCareTeamDirectory()


def get_mock_patient_directory() -> MockPatientDirectory:
    return _directory


def get_mock_medication() -> MockMedicationService:
    return _medication


def get_mock_condition_registry() -> MockConditionRegistry:
    return _conditions


def get_mock_care_team_directory() -> MockCareTeamDirectory:
    return _care_team
