"""Bridge adapter connecting Member 6's AI worker pipeline to Member 2's DocumentVault."""

from uuid import UUID

from app.ai.adapters.interfaces import DocumentVaultServiceProtocol as WorkerVaultProtocol
from app.ai.adapters.interfaces import QueuedDocumentJobDTO
from app.ai.schemas import DocumentExtractionOutput
from app.modules.documents.interfaces import DocumentVaultServiceProtocol as DocumentsProtocol
from app.modules.documents.schemas import ExtractedFactCreate, SourceReferenceCreate
from app.shared.enums import DataCategory

_FACT_CATEGORY_MAP: dict[str, str] = {
    "allergy": DataCategory.ALLERGIES.value,
    "condition": DataCategory.GENERAL_CONDITIONS.value,
    "observation": DataCategory.OBSERVATIONS.value,
    "medication": DataCategory.MEDICATIONS.value,
    "follow_up": DataCategory.CARE_TASKS.value,
}


class LiveDocumentVaultAdapter(WorkerVaultProtocol):
    """Translates between `app.modules.documents` and `app.ai.document_intelligence`."""

    is_mock_adapter = False

    def __init__(self, vault_service: DocumentsProtocol) -> None:
        self._vault = vault_service
        self._cached_bytes: dict[UUID, bytes] = {}

    def claim_next_queued_job(self, *, parser_version: str) -> QueuedDocumentJobDTO | None:
        del parser_version  # Uploaded jobs are created with `parser_version="v1"`.
        job = self._vault.claim_next_queued_job(parser_version=None)
        if job is None:
            return None

        doc, raw_bytes = self._vault.read_document_bytes(job.document_id)
        self._cached_bytes[doc.id] = raw_bytes
        return QueuedDocumentJobDTO(
            job_id=job.id,
            document_id=doc.id,
            patient_id=doc.patient_id,
            mime_type=doc.mime_type,
            title=doc.title,
            document_type_hint=doc.document_type,
            data_category=DataCategory.DOCUMENTS,
            attempts=job.attempts,
        )

    def read_document_bytes(self, document_id: UUID) -> bytes:
        cached = self._cached_bytes.pop(document_id, None)
        if cached is not None:
            return cached
        _, raw_bytes = self._vault.read_document_bytes(document_id)
        return raw_bytes

    def submit_extraction_results(
        self,
        *,
        job_id: UUID,
        document_id: UUID,
        extraction: DocumentExtractionOutput,
    ) -> int:
        del document_id
        if extraction.needs_manual_review and not extraction.facts:
            self._vault.mark_job_failed(
                job_id,
                error_code="MANUAL_REVIEW_REQUIRED",
                error_message=extraction.manual_review_reason,
                needs_manual_review=True,
            )
            return 0

        facts_input = [
            ExtractedFactCreate(
                fact_category=_FACT_CATEGORY_MAP.get(fact.fact_category, fact.fact_category),
                field_path=fact.field_path,
                extracted_value_json=dict(fact.extracted_value),
                confidence=fact.confidence,
                source_reference=SourceReferenceCreate(
                    page_number=fact.page_number,
                    section_label=fact.section_label,
                    text_span=fact.text_span,
                ),
            )
            for fact in extraction.facts
        ]
        created = self._vault.submit_extraction_results(job_id, facts_input)
        return len(created)

    def mark_job_failed(
        self,
        *,
        job_id: UUID,
        document_id: UUID,
        error_code: str,
        needs_manual_review: bool = False,
    ) -> None:
        del document_id
        self._vault.mark_job_failed(
            job_id,
            error_code=error_code,
            needs_manual_review=needs_manual_review,
        )
