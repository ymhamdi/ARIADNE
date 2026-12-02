"""Pydantic v2 schemas for `documents` APIs and worker/service contracts."""

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.shared.enums import (
    ActorRole,
    DocumentType,
    ProcessingJobStatus,
    VerificationStatus,
)
from app.shared.schemas import BaseDTO, SourceReferenceDTO


class SourceReferenceCreate(BaseDTO):
    page_number: int | None = Field(default=None, ge=1)
    section_label: str | None = Field(default=None, max_length=128)
    text_span: str | None = None
    bounding_box: dict[str, Any] | None = None


class SourceReferenceRecordDTO(BaseDTO):
    id: UUID
    document_id: UUID
    page_number: int | None = None
    section_label: str | None = None
    text_span: str | None = None
    bounding_box: dict[str, Any] | None = None
    created_at: datetime


class DocumentProcessingJobDTO(BaseDTO):
    id: UUID
    document_id: UUID
    parser_version: str
    status: ProcessingJobStatus
    attempts: int
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime


class DocumentDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    document_type: DocumentType
    title: str
    mime_type: str
    byte_size: int
    sha256_checksum: str
    uploaded_by_user_id: UUID
    uploaded_by_role: ActorRole
    organization_id: UUID | None = None
    uploaded_at: datetime
    document_date: date | None = None
    status: str
    latest_job: DocumentProcessingJobDTO | None = None


class DocumentUploadResponseDTO(BaseDTO):
    document_id: UUID
    job_id: UUID
    status: ProcessingJobStatus
    document: DocumentDTO


class ExtractedFactCreate(BaseDTO):
    fact_category: str = Field(min_length=1, max_length=64)
    field_path: str = Field(min_length=1, max_length=128)
    extracted_value_json: dict[str, Any]
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    source_reference: SourceReferenceCreate | None = None


class FactReviewCreate(BaseDTO):
    decision: Literal["confirmed", "corrected", "rejected"]
    corrected_value_json: dict[str, Any] | None = None
    comment: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _validate_correction_payload(self) -> "FactReviewCreate":
        if self.decision == "corrected" and not self.corrected_value_json:
            raise ValueError("corrected_value_json is required when decision is 'corrected'")
        if self.decision != "corrected" and self.corrected_value_json is not None:
            raise ValueError("corrected_value_json is only allowed when decision is 'corrected'")
        return self


class FactReviewDTO(BaseDTO):
    id: UUID
    fact_id: UUID
    reviewer_user_id: UUID
    reviewer_role: ActorRole
    organization_id: UUID | None = None
    decision: str
    corrected_value_json: dict[str, Any] | None = None
    comment: str | None = None
    reviewed_at: datetime


class ExtractedFactDTO(BaseDTO):
    id: UUID
    document_id: UUID
    job_id: UUID
    source_reference_id: UUID | None = None
    source_reference: SourceReferenceRecordDTO | None = None
    fact_category: str
    field_path: str
    extracted_value_json: dict[str, Any]
    confidence: float | None = None
    review_status: VerificationStatus
    reviews: list[FactReviewDTO] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ExtractedFactWithValueDTO(ExtractedFactDTO):
    effective_value_json: dict[str, Any]
    canonical_source_reference: SourceReferenceDTO | None = None
