"""Real adapters from the Workspaces BFF ports to teammates' published interfaces.

`PatientCoreDirectoryAdapter` implements `PatientDirectoryPort` over Member 2's
`PatientCoreServiceProtocol`. The BFF has already decided which categories the clinician may
see; each call here asks Member 2 for exactly one category so nothing else is loaded.
"""

from uuid import UUID

from app.modules.condition_registry.interfaces import ConditionRegistryServiceProtocol
from app.modules.medication.interfaces import MedicationServiceProtocol
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.modules.workspaces.ports import (
    AllergyRef,
    CareTeamLinkRef,
    ConditionCaseRef,
    DispenseRecordRef,
    MedicationRef,
    PatientProfileRef,
    TimelineItemRef,
)
from app.security.interfaces import ConsentServiceProtocol
from app.shared.enums import ActorRole, DataCategory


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


class ConditionRegistryAdapter:
    """Real adapter backed by Member 1's `ConditionRegistryServiceProtocol`."""

    is_mock_adapter = False

    def __init__(self, service: ConditionRegistryServiceProtocol) -> None:
        self._service = service

    def list_condition_cases(self, patient_id: UUID) -> list[ConditionCaseRef]:
        return [
            ConditionCaseRef(
                id=case.id,
                patient_id=case.patient_id,
                module_type=case.module_type,
                status=case.status,
                lead_clinician_id=case.lead_clinician_id,
            )
            for case in self._service.list_patient_cases(patient_id)
        ]


class CareTeamDirectoryAdapter:
    """Real adapter combining CareTeamMembership + clinician/org PatientAccessGrants."""

    is_mock_adapter = False

    def __init__(
        self,
        org_service: OrganizationServiceProtocol,
        consent_service: ConsentServiceProtocol,
    ) -> None:
        self._orgs = org_service
        self._consent = consent_service

    def list_clinician_patients(
        self,
        clinician_user_id: UUID,
        organization_id: UUID,
    ) -> list[CareTeamLinkRef]:
        if not self._orgs.has_active_org_membership(
            clinician_user_id,
            organization_id,
            ActorRole.CLINICIAN,
        ):
            return []

        by_patient: dict[UUID, CareTeamLinkRef] = {}
        for link in self._orgs.list_clinician_patients(clinician_user_id, organization_id):
            by_patient[link.patient_id] = CareTeamLinkRef(
                patient_id=link.patient_id,
                relationship_role=link.relationship_role,
                since=link.since,
            )

        for grant in self._consent.list_clinician_share_grants(
            clinician_user_id,
            organization_id,
        ):
            if grant.patient_id not in by_patient:
                by_patient[grant.patient_id] = CareTeamLinkRef(
                    patient_id=grant.patient_id,
                    relationship_role=grant.grant_type.value,
                    since=grant.valid_from,
                )
        return list(by_patient.values())


class MedicationAdapter:
    """Real adapter backed by Member 2's `MedicationServiceProtocol`."""

    is_mock_adapter = False

    def __init__(self, service: MedicationServiceProtocol) -> None:
        self._service = service

    def list_active_medications(self, patient_id: UUID) -> list[MedicationRef]:
        return [
            MedicationRef(
                medication_id=med.id,
                name=med.drug_name,
                dose_text=med.dose_text,
                verification_status=med.provenance.verification_status,
            )
            for med in self._service.list_active_medications(patient_id)
        ]

    def list_dispense_events_for_pharmacy(
        self,
        pharmacy_org_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[DispenseRecordRef], int]:
        records, total = self._service.list_dispense_events_for_pharmacy(
            pharmacy_org_id,
            limit=limit,
            offset=offset,
        )
        return (
            [
                DispenseRecordRef(
                    dispense_id=rec.dispense_id,
                    prescription_id=rec.prescription_id,
                    dispensed_at=rec.dispensed_at,
                    drug_name=rec.drug_name,
                    dose_text=rec.dose_text,
                    quantity_dispensed=rec.quantity_dispensed,
                    remaining_quantity=rec.remaining_quantity,
                    dispense_type=rec.dispense_type,
                    dispensed_by_user_id=rec.dispensed_by_user_id,
                    patient_reference=rec.patient_reference,
                )
                for rec in records
            ],
            total,
        )
