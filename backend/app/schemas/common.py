"""Shared schema building blocks."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.core.taxonomy import SPECIALTY_CODES, canonical_governorate
from app.core.time import client_datetime_to_utc

T = TypeVar("T")


class ORMModel(BaseModel):
    """Base for response models built from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class HealthOut(BaseModel):
    status: Literal["ok"] = "ok"
    database: Literal["ok", "error"]
    version: str
    environment: str


class AIMeta(BaseModel):
    model: str
    prompt_version: str
    latency_ms: int


class Notice(BaseModel):
    code: str
    level: Literal["info", "warning", "safety"]
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any | None = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody


# ---- reusable field types -------------------------------------------------------------------


def _check_specialty(code: str | None) -> str | None:
    if code is not None and code not in SPECIALTY_CODES:
        raise ValueError("Spécialité inconnue.")
    return code


def _check_governorate(name: str | None) -> str | None:
    if name is None or name == "":
        return None
    canonical = canonical_governorate(name)
    if canonical is None:
        raise ValueError("Gouvernorat inconnu.")
    return canonical


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]
OptionalText = Annotated[str | None, AfterValidator(_clean_text)]
SpecialtyCode = Annotated[str, AfterValidator(_check_specialty)]
OptionalSpecialtyCode = Annotated[str | None, AfterValidator(_check_specialty)]
GovernorateName = Annotated[str | None, AfterValidator(_check_governorate)]
# Client datetimes: naive values are interpreted as Africa/Tunis local time, stored as UTC.
ClientDateTime = Annotated[datetime, AfterValidator(client_datetime_to_utc)]
IdList = Annotated[list[int], Field(max_length=50)]
