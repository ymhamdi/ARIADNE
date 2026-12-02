"""Grounded document summary.

The model returns key points and dates, each with a verbatim ``quote``. Every item is checked
by code: the quote must be found in the document text (normalised, whole words) and the item text
must not contain forbidden content (diagnosis, advice, urgency, reassurance, interpretation that
the quote itself does not contain). Unverifiable items are dropped and counted in ``grounding``.
The narrative summary is checked against the whole document and replaced by a neutral notice if
it breaks a rule.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.ai.client import ChatOutcome, chat_json
from app.ai.prompts import SUMMARY_PROMPT_VERSION, SUMMARY_SYSTEM_PROMPT, summary_user_message
from app.ai.schemas import RawGroundedItem, RawSummary, summary_format
from app.ai.validators import (
    MAX_ITEM_TEXT_CHARS,
    MAX_QUOTE_CHARS,
    find_forbidden,
    find_result_judgements,
    is_grounded,
    numbers_supported,
)
from app.core.time import utcnow
from app.schemas.documents import DocumentAISummary, GroundedItem, Grounding

SUMMARY_MAX_CHARS = 6000  # ≈ 1 700–2 000 tokens: fits NUM_CTX with the prompt and the answer
MAX_ITEMS_PER_LIST = 12
MAX_LIMITATIONS = 6
MAX_OUTPUT_TOKENS = 1000

DISCLAIMER_FR = (
    "Résumé généré automatiquement par un modèle d'IA local à partir du texte du document. "
    "Il ne remplace pas la lecture par un professionnel de santé et ne contient aucune "
    "interprétation médicale : chaque point affiché est accompagné de l'extrait exact du "
    "document qui le justifie."
)
SUMMARY_REMOVED_FR = (
    "Résumé rédigé non affiché : il ne respectait pas les règles de sécurité (diagnostic, "
    "conseil, avis sur l'urgence, interprétation d'un résultat ou valeur absente du document). "
    "Consultez les points vérifiés ci-dessous."
)
SUMMARY_EMPTY_FR = "Aucun résumé rédigé n'a été produit ; consultez les points vérifiés ci-dessous."


@dataclass
class SummaryResult:
    summary: DocumentAISummary
    stats: dict[str, Any]
    analysed_text: str
    outcome: ChatOutcome[RawSummary]


def truncate_text(text: str, limit: int) -> tuple[str, bool]:
    """Cut ``text`` to at most ``limit`` characters, preferably at a word boundary."""
    if len(text) <= limit:
        return text, False
    cut = text[:limit]
    space = cut.rfind(" ", int(limit * 0.8))
    return (cut[:space] if space > 0 else cut), True


def _french_int(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def validate_summary(
    raw: RawSummary,
    *,
    document_text: str,
    analysed_chars: int,
    truncated: bool,
    model: str,
    generated_at: datetime,
) -> tuple[DocumentAISummary, dict[str, Any]]:
    """Apply the grounding and forbidden-content rules (pure function, unit-tested)."""
    rejections: Counter[str] = Counter()

    def keep(items: list[RawGroundedItem]) -> list[GroundedItem]:
        kept: list[GroundedItem] = []
        seen: set[tuple[str, str]] = set()
        for index, item in enumerate(items):
            text, quote = item.text.strip(), item.quote.strip()
            if index >= MAX_ITEMS_PER_LIST:
                reason: str | None = "too_many_items"
            elif not text or not quote:
                reason = "empty_text"
            elif len(text) > MAX_ITEM_TEXT_CHARS or len(quote) > MAX_QUOTE_CHARS:
                reason = "too_long"
            elif not is_grounded(quote, document_text):
                reason = "ungrounded_quote"
            elif (text, quote) in seen:
                reason = "duplicate"
            elif not numbers_supported(text, quote):
                reason = "unsupported_number"  # a value the quote does not contain
            elif find_result_judgements(text, reported_in=quote):
                reason = "result_interpretation"  # judging a value the document only reports
            else:
                violations = find_forbidden(text, [quote]) + [
                    v for v in find_forbidden(quote) if v.category == "instruction"
                ]
                reason = f"forbidden_{violations[0].category}" if violations else None
            if reason:
                rejections[reason] += 1
                continue
            seen.add((text, quote))
            kept.append(GroundedItem(text=text, quote=quote))
        return kept

    key_points = keep(raw.key_points)
    dates = keep(raw.dates)
    items_total = len(raw.key_points) + len(raw.dates)
    items_verified = len(key_points) + len(dates)

    narrative = raw.summary.strip()
    # The narrative has no quote of its own: no "reported wording" exemption for judgements,
    # and every value it writes must exist somewhere in the document.
    narrative_violations = find_forbidden(narrative, [document_text])
    if narrative_violations:
        narrative_reason: str | None = f"summary_forbidden_{narrative_violations[0].category}"
    elif find_result_judgements(narrative):
        narrative_reason = "summary_result_interpretation"
    elif not numbers_supported(narrative, document_text):
        narrative_reason = "summary_unsupported_number"
    else:
        narrative_reason = None
    summary_removed = narrative_reason is not None
    if narrative_reason:
        rejections[narrative_reason] += 1
        narrative = SUMMARY_REMOVED_FR
    elif not narrative or len(narrative) > 2000:
        narrative = SUMMARY_EMPTY_FR

    # The model's own "limitations" are unverifiable statements about the document (a real run
    # claimed reference values were missing while quoting them): only code-generated facts remain.
    limitations: list[str] = []
    if truncated:
        limitations.append(
            f"Document long : seuls les {_french_int(analysed_chars)} premiers caractères "
            "ont été analysés."
        )
    rejected_total = sum(rejections.values())
    if rejected_total:
        limitations.append(
            f"{rejected_total} élément(s) proposé(s) par l'IA ont été écartés par les contrôles "
            "automatiques (extrait introuvable dans le document ou formulation non autorisée)."
        )

    summary = DocumentAISummary(
        summary=narrative,
        key_points=key_points,
        dates=dates,
        limitations=limitations,
        grounding=Grounding(
            items_total=items_total,
            items_verified=items_verified,
            items_rejected=items_total - items_verified,
        ),
        model=model,
        prompt_version=SUMMARY_PROMPT_VERSION,
        generated_at=generated_at,
        disclaimer=DISCLAIMER_FR,
    )
    stats = {
        "items_total": items_total,
        "items_verified": items_verified,
        "items_rejected": items_total - items_verified,
        "rejections": dict(rejections),
        "summary_removed": summary_removed,
        "model_limitations_ignored": len(raw.limitations),
        "truncated": truncated,
    }
    return summary, stats


async def summarize(*, title: str, category: str, text: str) -> SummaryResult:
    analysed, truncated = truncate_text(text, SUMMARY_MAX_CHARS)
    outcome = await chat_json(
        system=SUMMARY_SYSTEM_PROMPT,
        user=summary_user_message(title, category, analysed),
        schema=summary_format(),
        parse=RawSummary.model_validate,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )
    summary, stats = validate_summary(
        outcome.value,
        document_text=text,
        analysed_chars=len(analysed),
        truncated=truncated,
        model=outcome.model,
        generated_at=utcnow(),
    )
    stats["attempts"] = outcome.attempts
    return SummaryResult(summary=summary, stats=stats, analysed_text=analysed, outcome=outcome)
