"""Medical documents and grounded AI summaries."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.models.enums import DocumentCategory, OcrStatus, TextSource
from app.schemas.common import OptionalText, ORMModel, Title


class GroundedItem(BaseModel):
    text: str
    quote: str  # verbatim excerpt verified against the document text


class Grounding(BaseModel):
    items_total: int
    items_verified: int
    items_rejected: int


class DocumentAISummary(BaseModel):
    summary: str
    key_points: list[GroundedItem]
    dates: list[GroundedItem]
    limitations: list[str]
    grounding: Grounding
    model: str
    prompt_version: str
    generated_at: datetime
    disclaimer: str


class DocumentOut(ORMModel):
    id: int
    patient_id: int
    title: str
    category: DocumentCategory
    document_date: date | None
    notes: str | None
    original_filename: str
    mime_type: str
    size_bytes: int
    sha256: str
    text_source: TextSource
    ocr_status: OcrStatus
    has_text: bool
    consultation_id: int | None
    has_ai_summary: bool
    created_at: datetime
    updated_at: datetime


class DocumentDetailOut(DocumentOut):
    text_content: str | None
    ai_summary: DocumentAISummary | None


class DocumentUpdate(BaseModel):
    """PATCH semantics.

    Setting ``text_content`` marks the text as manual and clears the AI summary.
    """

    title: Title | None = None
    category: DocumentCategory | None = None
    document_date: date | None = None
    notes: OptionalText = None
    consultation_id: int | None = None
    text_content: Annotated[str, StringConstraints(max_length=200_000)] | None = None
