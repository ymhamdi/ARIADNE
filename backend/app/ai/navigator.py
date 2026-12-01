"""AI Care Navigator — criteria extraction with deterministic post-processing.

The model only proposes criteria in closed vocabularies; the CODE decides what is kept:

* specialty — accepted only if a taxonomy synonym is literally in the query, or if the model's
  ``service_evidence`` is a verbatim span of the query that contains no symptom vocabulary.
  Otherwise ``None`` (anti-triage rule: symptoms are never mapped to a specialty);
* location — the model's span is used only if it is verbatim in the query (the service then
  resolves it against governorates / regions / known cities, falling back to the raw query);
* preferences — kept only if one of their trigger words is in the query;
* out of scope — deterministic patterns (diagnosis / medication / dose / urgency questions);
  the model's flag only counts when nothing searchable and no symptom was found.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.ai.client import ChatOutcome, chat_json
from app.ai.prompts import NAVIGATOR_SYSTEM_PROMPT, navigator_user_message
from app.ai.schemas import RawNavigatorCriteria, navigator_format
from app.ai.validators import (
    detect_out_of_scope,
    is_grounded,
    mentions_symptom,
    preference_grounded,
)
from app.core.taxonomy import find_specialties_in_text
from app.models.enums import PreferenceCode

MAX_OUTPUT_TOKENS = 200


@dataclass
class NavigatorExtraction:
    specialty_code: str | None
    specialty_basis: str | None  # "literal" | "evidence" | None
    location_span: str | None  # verbatim place text from the query (not yet resolved)
    preferences: list[PreferenceCode]
    out_of_scope: str | None  # category, "model_flag" or None
    mentions_symptoms: bool
    corrections: list[str] = field(default_factory=list)  # validator decisions (codes only)


def postprocess(query: str, raw: RawNavigatorCriteria) -> NavigatorExtraction:
    """Deterministic acceptance rules applied to the model's proposal (pure function)."""
    corrections: list[str] = []
    literal = find_specialties_in_text(query)
    proposed = raw.requested_service
    code: str | None = None
    basis: str | None = None
    if proposed and proposed in literal:
        code, basis = proposed, "literal"
    elif literal:
        if len(literal) == 1:
            code, basis = literal[0], "literal"
            corrections.append(
                "specialty_replaced_by_literal" if proposed else "specialty_added_from_literal"
            )
        else:
            corrections.append("specialty_ambiguous")
    elif proposed:
        evidence = raw.service_evidence
        if evidence and is_grounded(evidence, query) and not mentions_symptom(evidence):
            code, basis = proposed, "evidence"
        elif evidence and mentions_symptom(evidence):
            corrections.append("specialty_rejected_symptom_evidence")
        else:
            corrections.append("specialty_rejected_not_requested")

    location_span: str | None = None
    if raw.location:
        if is_grounded(raw.location, query):
            location_span = raw.location.strip()
        else:
            corrections.append("location_rejected_not_in_query")

    preferences: list[PreferenceCode] = []
    for pref in dict.fromkeys(raw.preferences):
        if preference_grounded(pref, query):
            preferences.append(pref)
        else:
            corrections.append(f"preference_rejected:{pref.value}")

    symptoms = mentions_symptom(query)
    out_of_scope = detect_out_of_scope(query)
    if out_of_scope is None and raw.out_of_scope:
        if code is None and location_span is None and not symptoms:
            out_of_scope = "model_flag"
        else:
            corrections.append("out_of_scope_flag_ignored")
    return NavigatorExtraction(
        specialty_code=code,
        specialty_basis=basis,
        location_span=location_span,
        preferences=preferences,
        out_of_scope=out_of_scope,
        mentions_symptoms=symptoms,
        corrections=corrections,
    )


async def extract_criteria(
    query: str,
) -> tuple[NavigatorExtraction, ChatOutcome[RawNavigatorCriteria]]:
    outcome = await chat_json(
        system=NAVIGATOR_SYSTEM_PROMPT,
        user=navigator_user_message(query),
        schema=navigator_format(),
        parse=RawNavigatorCriteria.model_validate,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )
    return postprocess(query, outcome.value), outcome
