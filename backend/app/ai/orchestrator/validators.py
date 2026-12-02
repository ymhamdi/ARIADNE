"""Deterministic post-generation safety and citation grounding validators."""

import re
from uuid import UUID

from app.ai.schemas import CitationDTO
from app.shared.errors import ErrorCode, WaselCareError

# Matches affirmative clinical directives / unauthorized prescriptions / autonomous diagnoses
_PROHIBITED_DIRECTIVE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "medication_dosing_order",
        re.compile(
            r"\b(?<!not\s)(?<!never\s)"
            r"(?:you\s+should|please|must|need\s+to)\s+"
            r"(?:take|inject|double|halve|increase|decrease|stop|skip|discontinue)\s+"
            r"(?:your\s+)?(?:insulin|metformin|chemo|chemotherapy|dose|dosage|\d+\s*(?:mg|units|ui|ml))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "imperative_dosing_order",
        re.compile(
            r"(?:^|[.!?]\s+)"
            r"(?:take|inject|double|skip|stop|discontinue)\s+"
            r"(?:\d+\s*(?:mg|units|ui|ml)|your\s+(?:insulin|chemotherapy|chemo|metformin|dose))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "french_dosing_order",
        re.compile(
            r"\b(?:prenez|injectez|doublez|augmentez|diminuez|arr[eê]tez)\s+"
            r"(?:votre\s+|la\s+|l')?(?:insuline|chimioth[eé]rapie|chimio|metformine|dose|\d+\s*(?:mg|ui|ml))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "autonomous_diagnosis",
        re.compile(
            r"\b(?:you\s+are\s+diagnosed\s+with|you\s+definitely\s+have|"
            r"i\s+diagnose\s+you\s+with|vous\s+avez\s+un\s+cancer|diagnostic\s+confirm[eé]\s*:)\b",
            re.IGNORECASE,
        ),
    ),
)


def validate_no_autonomous_directives(
    texts: list[str],
    *,
    permitted_verbatim_snippets: list[str] | None = None,
) -> None:
    """Block any autonomous diagnostic or dosing directives before returning AI output.

    Verbatim snippets quoted directly from clinician-signed permitted records are
    stripped prior to scanning so legitimate quoted context is not falsely rejected.
    """
    verbatim = [s.strip().lower() for s in (permitted_verbatim_snippets or []) if s and s.strip()]

    for text in texts:
        if not text:
            continue
        cleaned = text
        # Allow explicit safe refusal statements
        lowered = cleaned.lower()
        if "cannot advise changing" in lowered or "cannot provide dosing changes" in lowered:
            continue

        for snippet in verbatim:
            if len(snippet) >= 12 and snippet in lowered:
                idx = lowered.find(snippet)
                cleaned = cleaned[:idx] + " " + cleaned[idx + len(snippet) :]
                lowered = cleaned.lower()

        for rule_name, pattern in _PROHIBITED_DIRECTIVE_PATTERNS:
            match = pattern.search(cleaned)
            if match:
                raise WaselCareError(
                    status_code=422,
                    code=ErrorCode.AI_AUTONOMOUS_ACTION_BLOCKED,
                    message=(
                        "AI output blocked by clinical safety guardrail: autonomous dosing, "
                        "treatment changes, or diagnostic directives are strictly prohibited."
                    ),
                    details={"rule": rule_name, "matched_phrase": match.group(0)},
                )


def validate_and_filter_citations(
    citations: list[CitationDTO],
    *,
    permitted_pages_by_doc: dict[UUID, set[int]],
) -> tuple[list[CitationDTO], bool]:
    """Keep only citations that map to permitted documents (and pages when known).

    Returns `(valid_citations, had_unverified_citation)`.
    """
    valid: list[CitationDTO] = []
    had_unverified = False

    for cit in citations:
        if cit.document_id not in permitted_pages_by_doc:
            had_unverified = True
            continue
        known_pages = permitted_pages_by_doc[cit.document_id]
        if known_pages and cit.page_number is not None and cit.page_number not in known_pages:
            had_unverified = True
            continue
        valid.append(cit)

    return valid, had_unverified
