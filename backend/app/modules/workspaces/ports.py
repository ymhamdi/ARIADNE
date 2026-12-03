"""Consumer-side ports for the upstream services the Workspaces BFF composes.

These Protocols describe ONLY what `workspaces` needs. None of the providers are merged yet, so
`workspaces/mocks.py` supplies `MOCK_ADAPTER`s:

- `PatientDirectoryPort`  -> Member 2 `PatientCoreService` (profile, allergies, timeline)
- `MedicationPort`        -> Member 2 `MedicationService` (active meds, dispense log)
- `ConditionRegistryPort` -> Member 1 `ConditionRegistryService`
- `CareTeamDirectoryPort` -> Member 1 `OrganizationService`, which needs a new method
  (contract proposal in docs/modules/doctor-workspace/AGENT_GUIDE.md)

Every DTO here is a *read model* holding the minimum the workspace screens display.
"""

from datetime import date, datetime
from typing import Protocol, runtime_checkable
from uuid import UUID

from app.shared.enums import (
    ConditionCaseStatus,
    ConditionModuleType,
    DataCategory,
    VerificationStatus,
)
from app.shared.schemas import BaseDTO


class PatientProfileRef(BaseDTO):
    patient_id: UUID
    display_name: str
    date_of_birth: date | None = None
    sex: str | None = None
    city: str | None = None


class AllergyRef(BaseDTO):
    substance: str
    reaction: str | None = None
    severity: str | None = None
    verification_status: VerificationStatus


class TimelineItemRef(BaseDTO):
    occurred_at: datetime
    category: DataCategory
    title: str
    verification_status: VerificationStatus


class MedicationRef(BaseDTO):
    medication_id: UUID
    name: str
    dose_text: str | None = None
    verification_status: VerificationStatus


class ConditionCaseRef(BaseDTO):
    id: UUID
    patient_id: UUID
    module_type: ConditionModuleType
    status: ConditionCaseStatus
    lead_clinician_id: UUID | None = None


class CareTeamLinkRef(BaseDTO):
    patient_id: UUID
    relationship_role: str
    since: datetime


class DispenseRecordRef(BaseDTO):
    """Pharmacy-safe view of one dispense event (no patient identifier, no clinical context)."""

    dispense_id: UUID
    prescription_id: UUID
    dispensed_at: datetime
    drug_name: str
    dose_text: str | None = None
    quantity_dispensed: int
    remaining_quantity: int
    dispense_type: str  # "partial" | "full"
    dispensed_by_user_id: UUID
    patient_reference: str  # initials only, e.g. "S. B."


@runtime_checkable
class PatientDirectoryPort(Protocol):
    def patient_exists(self, patient_id: UUID) -> bool: ...

    def get_profile(self, patient_id: UUID) -> PatientProfileRef | None: ...

    def list_allergies(self, patient_id: UUID) -> list[AllergyRef]: ...

    def list_recent_timeline(
        self, patient_id: UUID, *, categories: set[DataCategory], limit: int
    ) -> list[TimelineItemRef]:
        """Return at most `limit` newest items whose category is in `categories`."""


@runtime_checkable
class MedicationPort(Protocol):
    def list_active_medications(self, patient_id: UUID) -> list[MedicationRef]: ...

    def list_dispense_events_for_pharmacy(
        self, pharmacy_org_id: UUID, *, limit: int, offset: int
    ) -> tuple[list[DispenseRecordRef], int]:
        """Dispense events recorded BY this pharmacy organization, newest first, plus total."""


@runtime_checkable
class ConditionRegistryPort(Protocol):
    def list_condition_cases(self, patient_id: UUID) -> list[ConditionCaseRef]: ...


@runtime_checkable
class CareTeamDirectoryPort(Protocol):
    def list_clinician_patients(
        self, clinician_user_id: UUID, organization_id: UUID
    ) -> list[CareTeamLinkRef]:
        """Patients linked to this clinician in this organization (care team or share grant)."""
