"""Explicit MOCK_ADAPTER implementations for unmerged sibling modules (M1/M2/M4/M5/M7).

Per AGENTS.md: "If a dependency module is not yet implemented, code against its
documented service interface / HTTP contract using a local mock adapter marked
explicitly as MOCK_ADAPTER—never wait passively or hack into another module's internals."
All data returned here is strictly synthetic.
"""

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid5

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
    QueuedDocumentJobDTO,
)
from app.ai.schemas import DocumentExtractionOutput
from app.shared.enums import (
    CareTaskStatus,
    ConditionModuleType,
    DataCategory,
    DocumentType,
    ProcessingJobStatus,
)
from app.shared.ids import new_uuid
from app.shared.schemas import ActorContext
from app.shared.time import utc_now

_NS = UUID("11111111-2222-3333-4444-555555555555")


def _synthetic_id(label: str, patient_id: UUID) -> UUID:
    return uuid5(_NS, f"{patient_id}:{label}")


class MockDocumentVaultService:
    """MOCK_ADAPTER for Member 2 DocumentVaultServiceProtocol (ADR-005)."""

    def __init__(self) -> None:
        self._jobs: dict[UUID, dict[str, Any]] = {}
        self._bytes_by_doc: dict[UUID, bytes] = {}
        self.submitted_extractions: dict[UUID, DocumentExtractionOutput] = {}
        self.failed_jobs: dict[UUID, dict[str, Any]] = {}

    def enqueue_synthetic_document(
        self,
        *,
        patient_id: UUID,
        title: str,
        content_bytes: bytes,
        mime_type: str = "application/pdf",
        document_id: UUID | None = None,
        job_id: UUID | None = None,
        document_type_hint: DocumentType | None = None,
        data_category: DataCategory = DataCategory.DOCUMENTS,
    ) -> QueuedDocumentJobDTO:
        doc_id = document_id or new_uuid()
        jid = job_id or new_uuid()
        job = QueuedDocumentJobDTO(
            job_id=jid,
            document_id=doc_id,
            patient_id=patient_id,
            mime_type=mime_type,
            title=title,
            document_type_hint=document_type_hint,
            data_category=data_category,
            attempts=0,
        )
        self._bytes_by_doc[doc_id] = content_bytes
        self._jobs[jid] = {"job": job, "status": ProcessingJobStatus.QUEUED}
        return job

    def claim_next_queued_job(self, *, parser_version: str) -> QueuedDocumentJobDTO | None:
        for entry in self._jobs.values():
            if entry["status"] == ProcessingJobStatus.QUEUED:
                entry["status"] = ProcessingJobStatus.PROCESSING
                entry["parser_version"] = parser_version
                job: QueuedDocumentJobDTO = entry["job"]
                job.attempts += 1
                return job
        return None

    def read_document_bytes(self, document_id: UUID) -> bytes:
        if document_id not in self._bytes_by_doc:
            raise FileNotFoundError(f"Synthetic document {document_id} not found in mock vault.")
        return self._bytes_by_doc[document_id]

    def submit_extraction_results(
        self,
        *,
        job_id: UUID,
        document_id: UUID,
        extraction: DocumentExtractionOutput,
    ) -> int:
        self.submitted_extractions[document_id] = extraction
        if job_id in self._jobs:
            self._jobs[job_id]["status"] = (
                ProcessingJobStatus.NEEDS_MANUAL_REVIEW
                if extraction.needs_manual_review
                else ProcessingJobStatus.COMPLETED
            )
        return len(extraction.facts)

    def mark_job_failed(
        self,
        *,
        job_id: UUID,
        document_id: UUID,
        error_code: str,
        needs_manual_review: bool = False,
    ) -> None:
        status = (
            ProcessingJobStatus.NEEDS_MANUAL_REVIEW
            if needs_manual_review
            else ProcessingJobStatus.FAILED
        )
        if job_id in self._jobs:
            self._jobs[job_id]["status"] = status
        self.failed_jobs[job_id] = {
            "document_id": document_id,
            "error_code": error_code,
            "status": status,
        }

    def get_job_status(self, job_id: UUID) -> ProcessingJobStatus | None:
        entry = self._jobs.get(job_id)
        return entry["status"] if entry else None


class MockPatientCoreService(PatientCoreServiceProtocol):
    """MOCK_ADAPTER for Member 2 PatientCoreServiceProtocol."""

    def get_patient_summary(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> PatientSummaryDTO:
        allergies = (
            [
                {
                    "id": str(_synthetic_id("allergy_penicillin", patient_id)),
                    "substance": "Penicillin",
                    "reaction": "Rash",
                    "verification_status": "patient_confirmed",
                    "source_document_id": str(_synthetic_id("doc_discharge", patient_id)),
                    "page_number": 1,
                }
            ]
            if DataCategory.ALLERGIES in allowed_categories
            else []
        )
        conditions = (
            [
                {
                    "id": str(_synthetic_id("cond_htn", patient_id)),
                    "label": "Hypertension (synthetic record)",
                    "verification_status": "clinician_verified",
                }
            ]
            if DataCategory.GENERAL_CONDITIONS in allowed_categories
            else []
        )
        observations = (
            [
                {
                    "id": str(_synthetic_id("obs_bp", patient_id)),
                    "label": "Blood Pressure",
                    "value": "128/78 mmHg",
                    "verification_status": "clinician_verified",
                }
            ]
            if DataCategory.OBSERVATIONS in allowed_categories
            else []
        )
        timeline = (
            [
                {
                    "event_type": "encounter",
                    "title": "Outpatient review (synthetic)",
                    "data_category": DataCategory.ENCOUNTERS.value,
                }
            ]
            if DataCategory.ENCOUNTERS in allowed_categories
            else []
        )
        return PatientSummaryDTO(
            patient_id=patient_id,
            display_label="Synthetic Patient",
            preferred_language="en",
            allergies=allergies,
            general_conditions=conditions,
            observations=observations,
            recent_timeline=timeline,
        )


class MockMedicationService(MedicationServiceProtocol):
    """MOCK_ADAPTER for Member 2 MedicationServiceProtocol."""

    def __init__(self, items_by_patient: dict[UUID, list[MedicationItemDTO]] | None = None) -> None:
        self._custom = items_by_patient or {}

    def list_medications(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> list[MedicationItemDTO]:
        if DataCategory.MEDICATIONS not in allowed_categories:
            return []
        if patient_id in self._custom:
            return self._custom[patient_id]
        doc_id = _synthetic_id("doc_discharge", patient_id)
        return [
            MedicationItemDTO(
                medication_id=_synthetic_id("med_metformin", patient_id),
                drug_name="Metformin",
                dose_text="850 mg",
                frequency="twice daily",
                status="active",
                verification_status="clinician_verified",
                source_document_id=doc_id,
            ),
            MedicationItemDTO(
                medication_id=_synthetic_id("med_ondansetron", patient_id),
                drug_name="Ondansetron",
                dose_text="8 mg",
                frequency="as needed post-session",
                status="active",
                verification_status="patient_confirmed",
                source_document_id=doc_id,
            ),
        ]


class MockCoordinationService(CoordinationServiceProtocol):
    """MOCK_ADAPTER for Member 4 CoordinationServiceProtocol."""

    def __init__(
        self, tasks_by_patient: dict[UUID, list[CareTaskSummaryDTO]] | None = None
    ) -> None:
        self._custom = tasks_by_patient or {}

    def list_open_tasks(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> list[CareTaskSummaryDTO]:
        if DataCategory.CARE_TASKS not in allowed_categories:
            return []
        if patient_id in self._custom:
            return self._custom[patient_id]
        return [
            CareTaskSummaryDTO(
                care_task_id=_synthetic_id("task_cbc", patient_id),
                title="Complete pre-cycle CBC lab check",
                status=CareTaskStatus.STATUS_UNKNOWN,
                due_at=utc_now() - timedelta(days=2),
                condition_case_id=_synthetic_id("case_cancer", patient_id),
                data_category=DataCategory.CARE_TASKS,
            ),
            CareTaskSummaryDTO(
                care_task_id=_synthetic_id("task_hba1c", patient_id),
                title="Quarterly HbA1c blood draw",
                status=CareTaskStatus.PENDING,
                due_at=utc_now() + timedelta(days=5),
                condition_case_id=_synthetic_id("case_diabetes", patient_id),
                data_category=DataCategory.CARE_TASKS,
            ),
        ]


class MockConditionRegistryService(ConditionRegistryServiceProtocol):
    """MOCK_ADAPTER for Member 1 ConditionRegistryServiceProtocol."""

    def list_active_cases(self, patient_id: UUID) -> list[ConditionCaseSummaryRefDTO]:
        return [
            ConditionCaseSummaryRefDTO(
                case_id=_synthetic_id("case_cancer", patient_id),
                patient_id=patient_id,
                module_type=ConditionModuleType.CANCER,
                status="active",
            ),
            ConditionCaseSummaryRefDTO(
                case_id=_synthetic_id("case_diabetes", patient_id),
                patient_id=patient_id,
                module_type=ConditionModuleType.DIABETES,
                status="active",
            ),
        ]


class MockCancerService(CancerServiceProtocol):
    """MOCK_ADAPTER for Member 5 CancerServiceProtocol."""

    def get_case_summary(self, case_id: UUID, *, actor: ActorContext) -> dict[str, Any]:
        return {
            "case_id": str(case_id),
            "module_type": "cancer",
            "diagnosis_label": "Breast Carcinoma (synthetic case)",
            "stage_summary": "Stage II — ongoing adjuvant schedule",
            "next_session_status": "Cycle 3 scheduled",
            "verification_status": "clinician_verified",
        }


class MockDiabetesService(DiabetesServiceProtocol):
    """MOCK_ADAPTER for Member 7 DiabetesServiceProtocol."""

    def get_case_summary(self, case_id: UUID, *, actor: ActorContext) -> dict[str, Any]:
        return {
            "case_id": str(case_id),
            "module_type": "diabetes",
            "diabetes_type": "Type 2 Diabetes (synthetic case)",
            "target_fasting_range_mg_dl": "80-130",
            "recent_14d_avg_mg_dl": 136,
            "latest_hba1c_percent": 7.1,
            "verification_status": "clinician_verified",
        }
