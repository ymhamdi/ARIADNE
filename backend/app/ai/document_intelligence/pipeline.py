"""End-to-end Document Intelligence processing pipeline (ADR-005 & Workflow 2)."""

from sqlalchemy.orm import Session

from app.ai.adapters.interfaces import DocumentVaultServiceProtocol, QueuedDocumentJobDTO
from app.ai.document_intelligence.extractor import extract_facts_from_pages
from app.ai.document_intelligence.pdf_parser import (
    MedicalDocumentParser,
    OCRProviderProtocol,
    get_default_ocr_provider,
)
from app.ai.gateway.interfaces import ModelGatewayProtocol
from app.ai.rag.chunker import DocumentChunkIndexer
from app.core.logging import get_logger
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent

logger = get_logger(__name__)

PARSER_VERSION = "waselcare-docintel-v1.0.0"


class DocumentIntelligencePipeline:
    """Processes DocumentProcessingJob entries into `ai_extracted` facts & RAG chunks."""

    def __init__(
        self,
        db: Session,
        *,
        vault_service: DocumentVaultServiceProtocol,
        gateway: ModelGatewayProtocol,
        event_bus: EventBusProtocol,
        ocr_provider: OCRProviderProtocol | None = None,
    ) -> None:
        self._db = db
        self._vault = vault_service
        self._gateway = gateway
        self._event_bus = event_bus
        resolved_ocr = ocr_provider or get_default_ocr_provider(
            llm_provider_hint=gateway.provider_name
        )
        self._parser = MedicalDocumentParser(ocr_provider=resolved_ocr)
        self._indexer = DocumentChunkIndexer(db, gateway=gateway)

    def process_next_job(self) -> bool:
        """Claim and process a single queued job. Returns True if a job was processed."""
        job = self._vault.claim_next_queued_job(parser_version=PARSER_VERSION)
        if job is None:
            return False
        self.process_job(job)
        return True

    def process_job(self, job: QueuedDocumentJobDTO) -> None:
        """Execute PDF/OCR parsing, fact extraction, chunk indexing, and event emission."""
        try:
            raw_bytes = self._vault.read_document_bytes(job.document_id)
            pages = self._parser.parse(raw_bytes, mime_type=job.mime_type)
            extraction = extract_facts_from_pages(
                document_id=job.document_id,
                pages=pages,
                document_type_hint=job.document_type_hint,
                default_data_category=job.data_category,
                gateway=self._gateway,
            )
            fact_count = self._vault.submit_extraction_results(
                job_id=job.job_id,
                document_id=job.document_id,
                extraction=extraction,
            )
            chunk_count = self._indexer.index_document_pages(
                document_id=job.document_id,
                patient_id=job.patient_id,
                pages=pages,
                data_category=job.data_category,
                section_label=job.title,
            )
            self._event_bus.publish(
                DomainEvent(
                    event_name="FactsExtracted",
                    producer_module="ai/doc_intel",
                    patient_id=job.patient_id,
                    payload={
                        "document_id": str(job.document_id),
                        "job_id": str(job.job_id),
                        "fact_count": fact_count,
                        "chunk_ready": chunk_count > 0,
                        "needs_manual_review": extraction.needs_manual_review,
                    },
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Document extraction failed for job_id=%s", job.job_id)
            self._vault.mark_job_failed(
                job_id=job.job_id,
                document_id=job.document_id,
                error_code="DOC_EXTRACTION_ERROR",
                needs_manual_review=True,
            )
            self._event_bus.publish(
                DomainEvent(
                    event_name="DocumentProcessingFailed",
                    producer_module="ai/doc_intel",
                    patient_id=job.patient_id,
                    payload={
                        "document_id": str(job.document_id),
                        "job_id": str(job.job_id),
                        "error_code": f"DOC_EXTRACTION_ERROR:{type(exc).__name__}",
                    },
                )
            )
