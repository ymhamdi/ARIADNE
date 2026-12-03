"""Service interface protocol for `documents` consumed by M2/M4/M6."""

from typing import Protocol
from uuid import UUID

from app.modules.documents.schemas import (
    DocumentDTO,
    DocumentProcessingJobDTO,
    ExtractedFactCreate,
    ExtractedFactDTO,
    ExtractedFactWithValueDTO,
)


class DocumentVaultServiceProtocol(Protocol):
    """Cross-module service boundary for private document vault and extraction jobs."""

    def claim_next_queued_job(
        self,
        *,
        parser_version: str | None = None,
    ) -> DocumentProcessingJobDTO | None:
        """Atomically claim the next queued processing job for worker execution."""

    def read_document_bytes(self, document_id: UUID) -> tuple[DocumentDTO, bytes]:
        """Read document metadata and raw bytes from private storage for worker/internal use."""

    def submit_extraction_results(
        self,
        job_id: UUID,
        facts: list[ExtractedFactCreate],
    ) -> list[ExtractedFactDTO]:
        """Persist AI-extracted candidate facts (always `ai_extracted`) and complete job."""

    def mark_job_failed(
        self,
        job_id: UUID,
        *,
        error_code: str,
        error_message: str | None = None,
        needs_manual_review: bool = False,
    ) -> DocumentProcessingJobDTO:
        """Mark a processing job as failed or needing manual review."""

    def get_extracted_fact(self, fact_id: UUID) -> ExtractedFactWithValueDTO:
        """Return an extracted fact with its effective (confirmed/corrected) value."""
