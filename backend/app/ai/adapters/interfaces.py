"""Service interface protocols consumed by AI Orchestrator & Worker.

Per AGENTS.md Rule 11 and ADR-005, `app/ai/` and `app/workers/` never import
other modules' ORM models or query their tables directly. They communicate
strictly via these typed Python Service Protocols.
"""

from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from app.ai.schemas import DocumentExtractionOutput
from app.shared.enums import CareTaskStatus, ConditionModuleType, DataCategory, DocumentType
from app.shared.schemas import ActorContext, BaseDTO


class QueuedDocumentJobDTO(BaseDTO):
    job_id: UUID
    document_id: UUID
    patient_id: UUID
    mime_type: str
    title: str
    document_type_hint: DocumentType | None = None
    data_category: DataCategory = DataCategory.DOCUMENTS
    attempts: int = 0


class DocumentMetadataDTO(BaseDTO):
    document_id: UUID
    patient_id: UUID
    title: str
    document_type: DocumentType
    data_category: DataCategory = DataCategory.DOCUMENTS


class DocumentVaultServiceProtocol(Protocol):
    """Member 2 `documents/interfaces.py` contract (ADR-005)."""

    def claim_next_queued_job(self, *, parser_version: str) -> QueuedDocumentJobDTO | None:
        """Atomically claim the next queued DocumentProcessingJob."""

    def read_document_bytes(self, document_id: UUID) -> bytes:
        """Read private document bytes from vault storage."""

    def submit_extraction_results(
        self,
        *,
        job_id: UUID,
        document_id: UUID,
        extraction: DocumentExtractionOutput,
    ) -> int:
        """Persist candidate ExtractedFact & SourceReference rows as `ai_extracted`."""

    def mark_job_failed(
        self,
        *,
        job_id: UUID,
        document_id: UUID,
        error_code: str,
        needs_manual_review: bool = False,
    ) -> None:
        """Mark processing job failed or needing manual review."""


class PatientSummaryDTO(BaseDTO):
    patient_id: UUID
    display_label: str
    preferred_language: str = "en"
    allergies: list[dict[str, Any]] = []
    general_conditions: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []
    recent_timeline: list[dict[str, Any]] = []


class PatientCoreServiceProtocol(Protocol):
    """Member 2 `patient_core/interfaces.py` contract."""

    def get_patient_summary(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> PatientSummaryDTO:
        """Return permission-filtered patient baseline summary."""


class MedicationItemDTO(BaseDTO):
    medication_id: UUID
    drug_name: str
    dose_text: str | None = None
    frequency: str | None = None
    status: str = "active"
    verification_status: str = "clinician_verified"
    condition_case_ids: list[UUID] = []
    source_document_id: UUID | None = None


class MedicationServiceProtocol(Protocol):
    """Member 2 `medication/interfaces.py` contract."""

    def list_medications(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> list[MedicationItemDTO]:
        """Return medications only when DataCategory.MEDICATIONS is allowed."""


class CareTaskSummaryDTO(BaseDTO):
    care_task_id: UUID
    title: str
    status: CareTaskStatus
    due_at: datetime | None = None
    condition_case_id: UUID | None = None
    data_category: DataCategory = DataCategory.CARE_TASKS


class CoordinationServiceProtocol(Protocol):
    """Member 4 `coordination/interfaces.py` contract."""

    def list_open_tasks(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> list[CareTaskSummaryDTO]:
        """Return open/overdue care tasks when DataCategory.CARE_TASKS is allowed."""


class ConditionCaseSummaryRefDTO(BaseDTO):
    case_id: UUID
    patient_id: UUID
    module_type: ConditionModuleType
    status: str


class ConditionRegistryServiceProtocol(Protocol):
    """Member 1 `condition_registry/interfaces.py` contract."""

    def list_active_cases(self, patient_id: UUID) -> list[ConditionCaseSummaryRefDTO]:
        """List active condition cases for a patient."""


class CancerServiceProtocol(Protocol):
    """Member 5 `cancer/interfaces.py` contract."""

    def get_case_summary(
        self,
        case_id: UUID,
        *,
        actor: ActorContext,
    ) -> dict[str, Any]:
        """Return oncology case summary (only invoked when CANCER is permitted)."""


class DiabetesServiceProtocol(Protocol):
    """Member 7 `diabetes/interfaces.py` contract."""

    def get_case_summary(
        self,
        case_id: UUID,
        *,
        actor: ActorContext,
    ) -> dict[str, Any]:
        """Return diabetes case summary (only invoked when DIABETES is permitted)."""
