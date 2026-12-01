"""Strict models for RAW model outputs + the JSON schemas sent as Ollama ``format``.

The ``format`` schema constrains decoding (closed vocabularies become enums: specialty codes,
preference codes, preparation reference ids and origins), and the Pydantic model re-checks the
parsed JSON (``extra="forbid"``). Content rules (grounding, references, forbidden content) are
applied afterwards by :mod:`app.ai.validators`, item by item.

Property order matters for generation quality: the verbatim evidence/quote is requested BEFORE
the derived value (service code, reformulated text), so the model copies first, then writes.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.taxonomy import SPECIALTY_CODES
from app.models.enums import PreferenceCode, PrepOrigin


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _blank_to_none(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        return None
    return value


# ---- navigator -------------------------------------------------------------------------------


class RawNavigatorCriteria(_Strict):
    service_evidence: str | None = Field(max_length=300)
    requested_service: str | None
    location: str | None = Field(max_length=200)
    preferences: list[PreferenceCode]
    out_of_scope: bool

    _blank = field_validator("service_evidence", "requested_service", "location", mode="before")(
        _blank_to_none
    )

    @field_validator("requested_service")
    @classmethod
    def _known_code(cls, value: str | None) -> str | None:
        if value is not None and value not in SPECIALTY_CODES:
            raise ValueError("code de spécialité inconnu")
        return value


def navigator_format() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "service_evidence": {"type": ["string", "null"]},
            "requested_service": {"enum": [*SPECIALTY_CODES, None]},
            "location": {"type": ["string", "null"]},
            "preferences": {
                "type": "array",
                "items": {"enum": [p.value for p in PreferenceCode]},
            },
            "out_of_scope": {"type": "boolean"},
        },
        "required": [
            "service_evidence",
            "requested_service",
            "location",
            "preferences",
            "out_of_scope",
        ],
        "additionalProperties": False,
    }


# ---- document summary --------------------------------------------------------------------------


class RawGroundedItem(_Strict):
    quote: str
    text: str


class RawSummary(_Strict):
    key_points: list[RawGroundedItem]
    dates: list[RawGroundedItem]
    summary: str
    limitations: list[str]


def summary_format() -> dict[str, Any]:
    grounded = {
        "type": "object",
        "properties": {"quote": {"type": "string"}, "text": {"type": "string"}},
        "required": ["quote", "text"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {
            "key_points": {"type": "array", "items": grounded},
            "dates": {"type": "array", "items": grounded},
            "summary": {"type": "string"},
            "limitations": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["key_points", "dates", "summary", "limitations"],
        "additionalProperties": False,
    }


# ---- consultation preparation ------------------------------------------------------------------

PREP_SECTIONS: tuple[str, ...] = (
    "reason",
    "symptoms",
    "history",
    "questions",
    "to_communicate",
    "gaps",
)


class RawPrepItem(_Strict):
    refs: list[str]
    origin: PrepOrigin
    quote: str | None
    text: str

    _blank = field_validator("quote", mode="before")(_blank_to_none)


class RawPreparation(_Strict):
    reason: list[RawPrepItem]  # 0 or 1 item (an array keeps the grammar simple)
    symptoms: list[RawPrepItem]
    history: list[RawPrepItem]
    questions: list[RawPrepItem]
    to_communicate: list[RawPrepItem]
    gaps: list[RawPrepItem]
    summary: str


def preparation_format(ref_ids: list[str]) -> dict[str, Any]:
    """Schema built per request: ``refs`` can only be ids that were actually provided."""

    def item(origins: list[str]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "refs": {"type": "array", "items": {"enum": list(ref_ids)}},
                "origin": {"enum": origins},
                "quote": {"type": ["string", "null"]},
                "text": {"type": "string"},
            },
            "required": ["refs", "origin", "quote", "text"],
            "additionalProperties": False,
        }

    sourced = item(["patient", "document", "consultation"])
    properties: dict[str, Any] = {
        section: {"type": "array", "items": item(["ai"]) if section == "gaps" else sourced}
        for section in PREP_SECTIONS
    }
    properties["summary"] = {"type": "string"}
    return {
        "type": "object",
        "properties": properties,
        "required": [*PREP_SECTIONS, "summary"],
        "additionalProperties": False,
    }
