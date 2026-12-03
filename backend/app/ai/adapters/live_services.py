"""Real adapters from the AI orchestrator's ports to the published module interfaces.

They replace the MOCK_ADAPTERs of `mock_services.py` in `app/ai/router.py`, so AI drafts are built
from the patient's own records. Every adapter reads through another module's service interface,
asks only for the categories the PolicyEngine allowed, and returns nothing for the others.
Each record keeps its `verification_status`, so a self-reported value never reads as verified.
"""

from typing import Any
from uuid import UUID

from app.ai.adapters.interfaces import (
    CancerServiceProtocol,
    CareTaskSummaryDTO,
    ConditionCaseSummaryRefDTO,
    ConditionRegistryServiceProtocol,
    CoordinationServiceProtocol,
    DiabetesServiceProtocol,
    MedicationItemDTO,
    MedicationServiceProtocol,
    PatientCoreServiceProtocol,
    PatientSummaryDTO,
)
from app.modules.cancer.interfaces import CancerServiceProtocol as CancerModule
from app.modules.condition_registry.interfaces import (
    ConditionRegistryServiceProtocol as ConditionRegistryModule,
)
from app.modules.coordination.interfaces import CoordinationServiceProtocol as CoordinationModule
from app.modules.diabetes.interfaces import DiabetesServiceProtocol as DiabetesModule
from app.modules.medication.interfaces import MedicationServiceProtocol as MedicationModule
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol as PatientCoreModule
from app.shared.enums import (
    ConditionCaseStatus,
    ConditionModuleType,
    DataCategory,
    ProvenanceSourceType,
)
from app.shared.schemas import ActorContext, ProvenanceMetadata

PATIENT_CORE_CATEGORIES = {
    DataCategory.PROFILE,
    DataCategory.ALLERGIES,
    DataCategory.GENERAL_CONDITIONS,
    DataCategory.OBSERVATIONS,
}
FOLLOWED_CASE_STATUSES = {ConditionCaseStatus.ACTIVE, ConditionCaseStatus.REMISSION}
TIMELINE_LIMIT = 10


def _source_document(
    provenance: ProvenanceMetadata, allowed_categories: set[DataCategory]
) -> tuple[UUID | None, int | None]:
    """Document and page behind a record, only for callers who may open documents."""
    if (
        DataCategory.DOCUMENTS not in allowed_categories
        or provenance.source_type != ProvenanceSourceType.DOCUMENT_EXTRACTION
    ):
        return None, None
    if provenance.source_reference is not None:
        return provenance.source_reference.document_id, provenance.source_reference.page_number
    return provenance.source_id, None


class LivePatientCoreAdapter(PatientCoreServiceProtocol):
    """Member 2 `patient_core`. The label is the patient's initials, never the full name."""

    is_mock_adapter = False

    def __init__(self, service: PatientCoreModule) -> None:
        self._service = service

    def get_patient_summary(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> PatientSummaryDTO:
        summary = self._service.get_patient_summary(
            patient_id, allowed_categories & PATIENT_CORE_CATEGORIES
        )
        allergies: list[dict[str, Any]] = []
        for allergy in summary.allergies:
            document_id, page_number = _source_document(allergy.provenance, allowed_categories)
            allergies.append(
                {
                    "id": str(allergy.id),
                    "substance": allergy.substance,
                    "reaction": allergy.reaction,
                    "severity": allergy.severity,
                    "verification_status": allergy.provenance.verification_status.value,
                    "source_document_id": str(document_id) if document_id else None,
                    "page_number": page_number,
                }
            )
        conditions = [
            {
                "id": str(condition.id),
                "label": condition.label,
                "clinical_status": condition.clinical_status,
                "verification_status": condition.provenance.verification_status.value,
            }
            for condition in summary.conditions
        ]
        observations = [
            {
                "id": str(item.id),
                "label": item.label,
                "value": " ".join(
                    str(part)
                    for part in (
                        item.value_numeric if item.value_numeric is not None else item.value_text,
                        item.unit,
                    )
                    if part is not None
                ),
                "effective_at": item.effective_at.isoformat(),
                "verification_status": item.provenance.verification_status.value,
            }
            for item in summary.recent_observations
        ]
        timeline = [
            {
                "event_type": event.event_type,
                "title": event.title,
                "event_time": event.event_time.isoformat(),
                "data_category": event.data_category.value,
            }
            for event in self._service.get_timeline(
                patient_id, allowed_categories, limit=TIMELINE_LIMIT
            ).items
        ]
        profile = summary.profile
        return PatientSummaryDTO(
            patient_id=patient_id,
            display_label=self._service.get_patient_initials(patient_id) or "Patient",
            preferred_language=(profile.preferred_language if profile else None) or "en",
            allergies=allergies,
            general_conditions=conditions,
            observations=observations,
            recent_timeline=timeline,
        )


class LiveMedicationAdapter(MedicationServiceProtocol):
    """Member 2 `medication`: active medication statements."""

    is_mock_adapter = False

    def __init__(self, service: MedicationModule) -> None:
        self._service = service

    def list_medications(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> list[MedicationItemDTO]:
        if DataCategory.MEDICATIONS not in allowed_categories:
            return []
        return [
            MedicationItemDTO(
                medication_id=med.id,
                drug_name=med.drug_name,
                dose_text=med.dose_text,
                frequency=med.frequency,
                status=med.status,
                verification_status=med.provenance.verification_status.value,
                condition_case_ids=[link.condition_case_id for link in med.case_links],
                source_document_id=_source_document(med.provenance, allowed_categories)[0],
            )
            for med in self._service.list_active_medications(patient_id)
        ]


class LiveCoordinationAdapter(CoordinationServiceProtocol):
    """Member 4 `coordination`: open care tasks, overdue ones flagged as status unknown."""

    is_mock_adapter = False

    def __init__(self, service: CoordinationModule) -> None:
        self._service = service

    def list_open_tasks(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> list[CareTaskSummaryDTO]:
        return [
            CareTaskSummaryDTO.model_validate(task.model_dump())
            for task in self._service.list_open_tasks(
                patient_id, allowed_categories=allowed_categories, actor=actor
            )
        ]


class LiveConditionRegistryAdapter(ConditionRegistryServiceProtocol):
    """Member 1 `condition_registry`: cases still being followed."""

    is_mock_adapter = False

    def __init__(self, service: ConditionRegistryModule) -> None:
        self._service = service

    def list_active_cases(self, patient_id: UUID) -> list[ConditionCaseSummaryRefDTO]:
        return [
            ConditionCaseSummaryRefDTO(
                case_id=case.id,
                patient_id=case.patient_id,
                module_type=case.module_type,
                status=case.status.value,
            )
            for case in self._service.list_patient_cases(
                patient_id, statuses=FOLLOWED_CASE_STATUSES
            )
        ]


class LiveCancerAdapter(CancerServiceProtocol):
    """Member 5 `cancer`. The orchestrator calls it only when CANCER is allowed."""

    is_mock_adapter = False

    def __init__(self, service: CancerModule) -> None:
        self._service = service

    def get_case_summary(self, case_id: UUID, *, actor: ActorContext) -> dict[str, Any]:
        summary = self._service.get_case_summary(case_id)
        return {
            "module_type": ConditionModuleType.CANCER.value,
            **summary.model_dump(mode="json", exclude={"patient_id"}),
        }


class LiveDiabetesAdapter(DiabetesServiceProtocol):
    """Member 7 `diabetes`. The orchestrator calls it only when DIABETES is allowed."""

    is_mock_adapter = False

    def __init__(self, service: DiabetesModule) -> None:
        self._service = service

    def get_case_summary(self, case_id: UUID, *, actor: ActorContext) -> dict[str, Any]:
        summary = self._service.get_case_summary(case_id)
        return {
            "module_type": ConditionModuleType.DIABETES.value,
            **summary.model_dump(mode="json", exclude={"patient_id"}),
        }
