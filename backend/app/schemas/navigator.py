"""AI Care Navigator and AI status."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.models.enums import PreferenceCode, ServiceType
from app.schemas.common import AIMeta, Notice, OptionalSpecialtyCode
from app.schemas.directory import CenterOut

SearchStatus = Literal["ready", "needs_more_information", "out_of_scope"]


class StructuredCriteriaIn(BaseModel):
    specialty_code: OptionalSpecialtyCode = None
    location: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    preferences: list[PreferenceCode] = Field(default_factory=list, max_length=8)
    service_type: ServiceType | None = None


class NavigatorSearchIn(BaseModel):
    query: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
        | None
    ) = None
    criteria: StructuredCriteriaIn | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> NavigatorSearchIn:
        if (self.query is None) == (self.criteria is None):
            raise ValueError(
                "Fournissez soit une demande en texte libre, soit des critères structurés."
            )
        return self


class MissingInfo(BaseModel):
    field: Literal["service", "location"]
    question: str


class SearchCriteria(BaseModel):
    requested_service: str | None = None
    requested_service_code: str | None = None
    location: str | None = None
    location_resolved: bool = False
    governorates: list[str] = Field(default_factory=list)
    preferences: list[PreferenceCode] = Field(default_factory=list)
    missing_information: list[MissingInfo] = Field(default_factory=list)
    search_status: SearchStatus = "ready"


class MatchReason(BaseModel):
    criterion: str  # "service" | "location" | a PreferenceCode
    matched: bool | None  # None = unknown in the directory
    label: str
    evidence: str | None = None


class NavigatorResult(BaseModel):
    center: CenterOut
    matched_service_ids: list[int]
    match_reasons: list[MatchReason]
    score: float
    distance_km: float | None
    in_requested_location: bool


class NavigatorResponse(BaseModel):
    mode: Literal["ai", "structured"]
    interaction_id: int | None = None
    criteria: SearchCriteria
    results: list[NavigatorResult]
    nearby_results: list[NavigatorResult] = Field(default_factory=list)
    notices: list[Notice] = Field(default_factory=list)
    ai: AIMeta | None = None


class AIStatusOut(BaseModel):
    ollama_reachable: bool
    model: str
    model_available: bool
    ollama_version: str | None = None
    message: str
