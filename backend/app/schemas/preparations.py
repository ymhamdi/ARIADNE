"""AI-assisted consultation preparation."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from pydantic import AliasChoices, BaseModel, Field, StringConstraints, field_validator

from app.models.enums import PreparationStatus, PrepOrigin
from app.schemas.common import AIMeta, ORMModel, ShortText, Title

LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


def _unique_ids(values: list[int]) -> list[int]:
    return list(dict.fromkeys(values))


class PrepSymptomIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]
    started_on: date | None = None
    notes: LongText | None = None


class PreparationInputs(BaseModel):
    """Patient-entered material.

    Reference ids given to the model: R, S1.., Q1.., I1.., D<id>, C<id>.
    """

    reason: LongText | None = None
    symptoms: list[PrepSymptomIn] = Field(default_factory=list, max_length=15)
    questions: list[ShortText] = Field(default_factory=list, max_length=15)
    info_to_share: list[ShortText] = Field(default_factory=list, max_length=15)
    document_ids: list[int] = Field(default_factory=list, max_length=10)
    consultation_ids: list[int] = Field(default_factory=list, max_length=10)

    _dedupe = field_validator("document_ids", "consultation_ids")(_unique_ids)


class PrepItem(BaseModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=16)]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    origin: PrepOrigin
    refs: list[str] = Field(default_factory=list, max_length=10)
    quote: Annotated[str, StringConstraints(max_length=600)] | None = None
    edited: bool = False


class PreparationContent(BaseModel):
    summary: Annotated[str, StringConstraints(max_length=2000)] = ""
    reason: PrepItem | None = None
    symptoms: list[PrepItem] = Field(default_factory=list, max_length=30)
    history: list[PrepItem] = Field(default_factory=list, max_length=30)
    questions: list[PrepItem] = Field(default_factory=list, max_length=30)
    to_communicate: list[PrepItem] = Field(default_factory=list, max_length=30)
    gaps: list[PrepItem] = Field(default_factory=list, max_length=30)


class PreparationValidation(BaseModel):
    items_total: int
    items_rejected: int
    warnings: list[str] = Field(default_factory=list)


class PreparationOut(ORMModel):
    id: int
    patient_id: int
    title: str
    appointment_id: int | None
    status: PreparationStatus
    inputs: PreparationInputs
    ai_draft: PreparationContent | None
    content: PreparationContent | None
    ai: AIMeta | None = Field(default=None, validation_alias=AliasChoices("ai", "ai_meta"))
    validation: PreparationValidation | None
    generated_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PreparationCreate(BaseModel):
    title: Title
    appointment_id: int | None = None
    inputs: PreparationInputs


class PreparationUpdate(BaseModel):
    """PATCH semantics."""

    title: Title | None = None
    appointment_id: int | None = None
    inputs: PreparationInputs | None = None
    content: PreparationContent | None = None
    status: PreparationStatus | None = None
