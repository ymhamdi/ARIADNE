"""Consultation preparation — the model ORGANISES the patient's own material.

Inputs are numbered (``R``, ``S1…``, ``Q1…``, ``I1…``, ``D<id>``, ``C<id>``); the ``format`` schema
only allows those ids in ``refs``. Every proposed item is then checked by
:func:`app.ai.validators.check_prep_item` (known refs, origin ⇄ ref types, grounded quotes,
forbidden content) and dropped + counted when it fails. Deterministic completion: every patient
input the model did not reuse (or that did not fit in the prompt) is added verbatim with origin
``patient``, so no question or symptom of the patient is ever lost; symptoms are sorted by the
start date the patient gave.
"""

from __future__ import annotations

import re
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.ai.client import ChatOutcome, chat_json
from app.ai.prompts import PREPARATION_SYSTEM_PROMPT, preparation_user_message
from app.ai.schemas import PREP_SECTIONS, RawPreparation, preparation_format
from app.ai.summary import truncate_text
from app.ai.validators import check_prep_item, find_forbidden
from app.models.enums import PrepOrigin
from app.schemas.preparations import (
    PreparationContent,
    PreparationInputs,
    PreparationValidation,
    PrepItem,
)

PROMPT_BUDGET_CHARS = 6000  # numbered entries sent to the model (NUM_CTX = 4096 tokens)
DOC_EXCERPT_MIN_CHARS = 300
DOC_EXCERPT_MAX_CHARS = 1500
CONSULTATION_FIELD_MAX_CHARS = 300
MAX_ITEMS_PER_SECTION = 20
MAX_REFS_PER_ITEM = 10
MAX_OUTPUT_TOKENS = 1500

REJECTION_LABELS_FR: dict[str, str] = {
    "unknown_ref": "référence inconnue",
    "missing_ref": "référence manquante",
    "origin_mismatch": "origine incohérente avec les références",
    "ai_origin_not_allowed": "origine IA non autorisée dans cette rubrique",
    "missing_quote": "extrait du document manquant",
    "ungrounded_quote": "extrait introuvable dans la source",
    "ungrounded_gap": "information manquante sans lien avec vos saisies",
    "forbidden_diagnosis": "diagnostic ou hypothèse",
    "forbidden_treatment": "conseil de traitement ou de dose",
    "forbidden_urgency": "avis sur l'urgence ou la gravité",
    "forbidden_reassurance": "formulation rassurante",
    "forbidden_interpretation": "interprétation de résultat",
    "forbidden_instruction": "instruction injectée",
    "too_long": "texte trop long",
    "too_many_items": "trop d'éléments",
    "too_many_refs": "trop de références",
    "empty_text": "texte vide",
    "extra_reason": "motif en double",
}

_SPACES = re.compile(r"\s+")


@dataclass(frozen=True)
class DocumentInput:
    id: int
    title: str
    category: str
    document_date: date | None
    text: str | None


@dataclass(frozen=True)
class ConsultationInput:
    id: int
    consulted_on: date
    label: str
    reason: str | None
    notes: str | None
    outcome: str | None


@dataclass
class PrepSource:
    ref: str
    origin: PrepOrigin
    prompt_line: str
    text: str  # full source text: grounding of quotes + "reported wording" exemption
    fallback_section: str | None = None  # patient inputs: where the verbatim copy goes
    fallback_text: str | None = None
    started_on: date | None = None
    sent: bool = True  # False when it did not fit in the prompt budget


@dataclass
class PrepGeneration:
    content: PreparationContent
    validation: PreparationValidation
    stats: dict[str, Any]
    prompt_text: str
    outcome: ChatOutcome[RawPreparation]


def _fr_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def _flat(text: str) -> str:
    return _SPACES.sub(" ", text).strip()


def build_sources(
    inputs: PreparationInputs,
    documents: list[DocumentInput],
    consultations: list[ConsultationInput],
) -> tuple[list[PrepSource], list[str]]:
    """Number the patient's material and fit it into the prompt budget."""
    sources: list[PrepSource] = []
    if inputs.reason:
        sources.append(
            PrepSource(
                "R",
                PrepOrigin.patient,
                f"R : motif de consultation : {_flat(inputs.reason)}",
                inputs.reason,
                "reason",
                inputs.reason,
            )
        )
    for i, symptom in enumerate(inputs.symptoms, 1):
        parts = [f"S{i} : symptôme : {_flat(symptom.text)}"]
        fallback = symptom.text
        if symptom.started_on:
            parts.append(f"début : {_fr_date(symptom.started_on)}")
            fallback += f" (début indiqué : {_fr_date(symptom.started_on)})"
        if symptom.notes:
            parts.append(f"précisions : {_flat(symptom.notes)}")
            fallback += f" — {symptom.notes}"
        sources.append(
            PrepSource(
                f"S{i}",
                PrepOrigin.patient,
                " ; ".join(parts),
                fallback,
                "symptoms",
                fallback,
                symptom.started_on,
            )
        )
    for i, question in enumerate(inputs.questions, 1):
        sources.append(
            PrepSource(
                f"Q{i}",
                PrepOrigin.patient,
                f"Q{i} : question du patient : {_flat(question)}",
                question,
                "questions",
                question,
            )
        )
    for i, info in enumerate(inputs.info_to_share, 1):
        sources.append(
            PrepSource(
                f"I{i}",
                PrepOrigin.patient,
                f"I{i} : information à transmettre : {_flat(info)}",
                info,
                "to_communicate",
                info,
            )
        )

    warnings: list[str] = []
    used = 0
    for source in sources:  # patient entries first: they are never dropped, only not sent
        if used + len(source.prompt_line) > PROMPT_BUDGET_CHARS:
            source.sent = False
        else:
            used += len(source.prompt_line) + 1
    unsent = [s.ref for s in sources if not s.sent]
    if unsent:
        warnings.append(
            "Entrées trop longues pour être transmises au modèle, reprises telles quelles : "
            + ", ".join(unsent)
            + "."
        )

    shared = len(documents) + len(consultations)
    per_source = (
        max(
            DOC_EXCERPT_MIN_CHARS,
            min(DOC_EXCERPT_MAX_CHARS, (PROMPT_BUDGET_CHARS - used) // shared),
        )
        if shared
        else 0
    )
    for doc in documents:
        header = f"D{doc.id} : document « {_flat(doc.title)} » ({doc.category}"
        header += f", {_fr_date(doc.document_date)})" if doc.document_date else ")"
        if doc.text and doc.text.strip():
            excerpt, cut = truncate_text(_flat(doc.text), per_source)
            line = f"{header} — {'début du ' if cut else ''}texte : {excerpt}"
        else:
            line = f"{header} — texte non disponible"
        sources.append(PrepSource(f"D{doc.id}", PrepOrigin.document, line, doc.text or ""))
    for consultation in consultations:
        fields = [
            f"C{consultation.id} : consultation du {_fr_date(consultation.consulted_on)}",
            _flat(consultation.label),
        ]
        for label, value in (
            ("motif", consultation.reason),
            ("notes", consultation.notes),
            ("conclusion", consultation.outcome),
        ):
            if value and value.strip():
                fields.append(f"{label} : {truncate_text(_flat(value), per_source // 3 or 1)[0]}")
        full = " ".join(
            v for v in (consultation.reason, consultation.notes, consultation.outcome) if v
        )
        sources.append(
            PrepSource(f"C{consultation.id}", PrepOrigin.consultation, " — ".join(fields), full)
        )
    return sources, warnings


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


def validate_preparation(
    raw: RawPreparation, sources: list[PrepSource], warnings: list[str] | None = None
) -> tuple[PreparationContent, PreparationValidation, dict[str, Any]]:
    """Validate every proposed item, complete with skipped patient inputs (pure function)."""
    known = {s.ref: s.text for s in sources if s.sent}
    by_ref = {s.ref: s for s in sources}
    rejections: Counter[str] = Counter()
    kept: dict[str, list[PrepItem]] = {section: [] for section in PREP_SECTIONS}
    items_total = 0
    for section in PREP_SECTIONS:
        for index, item in enumerate(getattr(raw, section)):
            items_total += 1
            refs = list(dict.fromkeys(ref.strip() for ref in item.refs))
            if section != "reason" and index >= MAX_ITEMS_PER_SECTION:
                reason: str | None = "too_many_items"
            elif len(refs) > MAX_REFS_PER_ITEM:
                reason = "too_many_refs"
            else:
                reason = check_prep_item(
                    section=section,
                    origin=item.origin,
                    refs=refs,
                    quote=item.quote,
                    text=item.text,
                    sources=known,
                )
            if reason is None and section == "reason" and kept["reason"]:
                reason = "extra_reason"
            if reason:
                rejections[reason] += 1
                continue
            kept[section].append(
                PrepItem(
                    id=_new_id(),
                    text=item.text.strip(),
                    origin=item.origin,
                    refs=refs,
                    quote=item.quote.strip() if item.quote else None,
                    edited=False,
                )
            )

    # Deterministic completion: patient inputs that no kept item reuses are added verbatim.
    covered = {
        ref
        for section in PREP_SECTIONS
        if section != "gaps"
        for it in kept[section]
        for ref in it.refs
    }
    auto_added: list[str] = []
    for source in sources:
        if source.origin != PrepOrigin.patient or source.ref in covered:
            continue
        if not source.fallback_text or not source.fallback_section:
            continue
        item = PrepItem(
            id=_new_id(),
            text=source.fallback_text[:1000],
            origin=PrepOrigin.patient,
            refs=[source.ref],
            quote=None,
            edited=False,
        )
        section = source.fallback_section
        if section == "reason" and kept["reason"]:
            section = "to_communicate"
        kept[section].append(item)
        auto_added.append(source.ref)

    def first_start(item: PrepItem) -> date:
        starts = [by_ref[r].started_on for r in item.refs if r in by_ref and by_ref[r].started_on]
        return min(d for d in starts if d) if starts else date.max

    kept["symptoms"].sort(key=first_start)

    summary = raw.summary.strip()
    summary_violations = find_forbidden(summary, [s.text for s in sources])
    summary_removed = bool(summary_violations) or len(summary) > 2000
    all_warnings = list(warnings or [])
    if summary_removed:
        summary = ""
        all_warnings.append(
            "Le résumé rédigé par l'IA a été retiré (formulation non autorisée ou trop longue)."
        )
    items_rejected = sum(rejections.values())
    if items_rejected:
        details = ", ".join(
            f"{REJECTION_LABELS_FR.get(code, code)} ({count})"
            for code, count in rejections.most_common()
        )
        all_warnings.append(
            f"{items_rejected} élément(s) proposé(s) par l'IA ont été écartés : {details}."
        )
    if auto_added:
        all_warnings.append(
            "Entrées du patient non reprises par l'IA, ajoutées telles quelles : "
            + ", ".join(auto_added)
            + "."
        )
    unused = [
        s.ref
        for s in sources
        if s.origin != PrepOrigin.patient
        and not any(s.ref in it.refs for section in PREP_SECTIONS for it in kept[section])
    ]
    if unused:
        documents = sum(1 for ref in unused if ref.startswith("D"))
        consultations = len(unused) - documents
        parts = [
            f"{count} {noun}"
            for count, noun in (
                (documents, "document(s)"),
                (consultations, "consultation(s) passée(s)"),
            )
            if count
        ]
        all_warnings.append(
            "Non repris par l'IA : "
            + " et ".join(parts)
            + " que vous aviez sélectionné(s). Relisez-les vous-même avant la consultation."
        )

    content = PreparationContent(
        summary=summary,
        reason=kept["reason"][0] if kept["reason"] else None,
        symptoms=kept["symptoms"],
        history=kept["history"],
        questions=kept["questions"],
        to_communicate=kept["to_communicate"],
        gaps=kept["gaps"],
    )
    validation = PreparationValidation(
        items_total=items_total, items_rejected=items_rejected, warnings=all_warnings
    )
    stats = {
        "items_total": items_total,
        "items_rejected": items_rejected,
        "rejections": dict(rejections),
        "auto_added": auto_added,
        "summary_removed": summary_removed,
    }
    return content, validation, stats


async def generate(sources: list[PrepSource], warnings: list[str]) -> PrepGeneration:
    sent = [s for s in sources if s.sent]
    prompt_text = preparation_user_message([s.prompt_line for s in sent])
    outcome = await chat_json(
        system=PREPARATION_SYSTEM_PROMPT,
        user=prompt_text,
        schema=preparation_format([s.ref for s in sent]),
        parse=RawPreparation.model_validate,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )
    content, validation, stats = validate_preparation(outcome.value, sources, warnings)
    stats["attempts"] = outcome.attempts
    return PrepGeneration(
        content=content,
        validation=validation,
        stats=stats,
        prompt_text=prompt_text,
        outcome=outcome,
    )
