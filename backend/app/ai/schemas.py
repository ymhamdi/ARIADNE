"""Pydantic v2 schemas and DTOs for WaselCare AI capabilities and Document Intelligence."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from app.shared.enums import (
    AIOutputStatus,
    DataCategory,
    DocumentType,
    VerificationStatus,
)
from app.shared.schemas import BaseDTO

AI_DRAFT_BANNER = "AI DRAFT — REQUIRES HUMAN REVIEW. Not a medical diagnosis or prescription."


class CitationDTO(BaseDTO):
    """Grounded reference linking an AI statement back to a permitted record or document page."""

    document_id: UUID
    page_number: int | None = Field(default=None, ge=1)
    section: str | None = None
    text_span: str | None = None
    source_id: UUID | None = None
    data_category: DataCategory = DataCategory.DOCUMENTS


class RetrievedChunkDTO(BaseDTO):
    """Permission-filtered chunk returned by the hybrid pgvector + FTS retriever."""

    chunk_id: UUID
    document_id: UUID
    patient_id: UUID
    page_number: int = Field(ge=1)
    chunk_index: int = Field(ge=0)
    section_label: str | None = None
    content_text: str
    data_category: DataCategory
    score: float = Field(ge=0.0)


class CitedQARequest(BaseDTO):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    condition_case_id: UUID | None = None
    language: str = Field(default="en", pattern="^(en|fr|ar)$")


class CitedQAResponseDTO(BaseDTO):
    generation_id: UUID
    patient_id: UUID
    question: str
    answer: str
    citations: list[CitationDTO] = Field(default_factory=list)
    ai_status: AIOutputStatus = AIOutputStatus.DRAFT
    is_draft: bool = True
    draft_banner: str = AI_DRAFT_BANNER
    insufficient_evidence: bool = False
    uncertainty_note: str | None = None
    model_provider: str
    model_name: str
    prompt_version: str
    allowed_categories: list[DataCategory] = Field(default_factory=list)
    created_at: datetime


class PlainExplainRequest(BaseDTO):
    source_text: str | None = Field(default=None, max_length=6000)
    document_id: UUID | None = None
    page_number: int | None = Field(default=None, ge=1)
    language: str = Field(default="en", pattern="^(en|fr|ar)$")


class AIExplanationDTO(BaseDTO):
    generation_id: UUID
    patient_id: UUID
    plain_summary: str
    key_takeaways: list[str] = Field(default_factory=list)
    questions_for_doctor: list[str] = Field(default_factory=list)
    citations: list[CitationDTO] = Field(default_factory=list)
    ai_status: AIOutputStatus = AIOutputStatus.DRAFT
    is_draft: bool = True
    draft_banner: str = AI_DRAFT_BANNER
    insufficient_evidence: bool = False
    uncertainty_note: str | None = None
    model_provider: str
    model_name: str
    prompt_version: str
    created_at: datetime


class ConsultationPrepRequest(BaseDTO):
    encounter_focus: str | None = Field(default=None, max_length=500)
    include_condition_case_ids: list[UUID] = Field(default_factory=list)
    language: str = Field(default="en", pattern="^(en|fr|ar)$")


class HandoverDraftRequest(BaseDTO):
    target_specialty: str | None = Field(default=None, max_length=200)
    purpose_note: str | None = Field(default=None, max_length=500)
    language: str = Field(default="en", pattern="^(en|fr|ar)$")


class AIGenerationDTO(BaseDTO):
    generation_id: UUID
    patient_id: UUID
    capability_name: str
    model_provider: str
    model_name: str
    prompt_version: str
    ai_status: AIOutputStatus
    is_draft: bool = True
    draft_banner: str = AI_DRAFT_BANNER
    output: dict[str, Any]
    citations: list[CitationDTO] = Field(default_factory=list)
    uncertainty_note: str | None = None
    reviewed_by_user_id: UUID | None = None
    reviewed_at: datetime | None = None
    review_comment: str | None = None
    created_at: datetime


class AIReviewRequest(BaseDTO):
    decision: Literal["approved", "rejected"]
    comment: str | None = Field(default=None, max_length=1000)


class CoordinationFlagDTO(BaseDTO):
    flag_id: UUID
    flag_type: Literal["missing_followup", "status_unknown", "medication_inconsistency"]
    severity: Literal["info", "attention"]
    title: str
    description: str
    status_label: str = "Follow-up status unknown / pending human review"
    data_category: DataCategory
    citations: list[CitationDTO] = Field(default_factory=list)
    requires_human_review: bool = True


class CoordinationFlagsResponseDTO(BaseDTO):
    generation_id: UUID
    patient_id: UUID
    ai_status: AIOutputStatus = AIOutputStatus.DRAFT
    is_draft: bool = True
    draft_banner: str = AI_DRAFT_BANNER
    flags: list[CoordinationFlagDTO] = Field(default_factory=list)
    model_provider: str
    model_name: str
    prompt_version: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Document Intelligence schemas (ADR-005 boundary with Member 2)
# ---------------------------------------------------------------------------


class ParsedDocumentPage(BaseDTO):
    page_number: int = Field(ge=1)
    text: str
    extraction_method: Literal[
        "pymupdf_text",
        "ocr_tesseract",
        "ocr_gemini_vision",
        "ocr_mock",
        "image_empty",
    ]
    char_count: int = Field(ge=0)


class DocumentClassificationResult(BaseDTO):
    document_type: DocumentType
    confidence: float = Field(ge=0.0, le=1.0)
    language: Literal["en", "fr", "mixed", "unknown"] = "en"


class ExtractedFactCandidate(BaseDTO):
    """Schema-constrained candidate fact with mandatory exact page/span provenance."""

    fact_category: Literal[
        "allergy",
        "medication",
        "condition",
        "observation",
        "follow_up",
    ]
    field_path: str
    extracted_value: dict[str, Any]
    confidence: float = Field(ge=0.0, le=1.0)
    page_number: int = Field(ge=1)
    section_label: str | None = None
    text_span: str = Field(min_length=2, max_length=1000)
    data_category: DataCategory = DataCategory.DOCUMENTS
    verification_status: VerificationStatus = VerificationStatus.AI_EXTRACTED


class DocumentExtractionOutput(BaseDTO):
    document_id: UUID
    document_type: DocumentType
    classification_confidence: float = Field(ge=0.0, le=1.0)
    facts: list[ExtractedFactCandidate] = Field(default_factory=list)
    needs_manual_review: bool = False
    manual_review_reason: str | None = None
