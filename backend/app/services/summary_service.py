"""Grounded AI summary of a patient's own document (``POST /documents/{id}/summarize``)."""

from __future__ import annotations

import time

from sqlalchemy.orm import Session

from app.ai import summary as ai_summary
from app.ai.client import AIError
from app.ai.prompts import SUMMARY_PROMPT_VERSION
from app.ai.summary import SUMMARY_MAX_CHARS, truncate_text
from app.ai.tracking import record_interaction
from app.core.errors import AppError
from app.models.enums import AIKind, AIStatus, AuditOutcome
from app.models.records import MedicalDocument
from app.models.user import User
from app.schemas.documents import DocumentDetailOut
from app.services import audit
from app.services.audit import AuditAction


def _owned_document(db: Session, user: User, document_id: int) -> MedicalDocument:
    document = db.get(MedicalDocument, document_id)
    if document is None or document.patient_id != user.id:
        raise AppError(404, "document_not_found", "Document introuvable.")
    return document


async def summarize_document(
    db: Session, user: User, document_id: int, *, ip_address: str | None = None
) -> DocumentDetailOut:
    document = _owned_document(db, user, document_id)
    if not document.has_text:
        raise AppError(
            409,
            "no_text_available",
            "Ce document n'a pas de texte exploitable : lancez l'extraction du texte ou "
            "saisissez-le manuellement avant de demander un résumé.",
        )
    text = document.text_content or ""
    started = time.perf_counter()
    try:
        result = await ai_summary.summarize(
            title=document.title, category=document.category.value, text=text
        )
    except AIError as exc:
        record_interaction(
            db,
            user=user,
            kind=AIKind.document_summary,
            prompt_version=SUMMARY_PROMPT_VERSION,
            status=exc.ai_status,
            latency_ms=int((time.perf_counter() - started) * 1000),
            input_text=truncate_text(text, SUMMARY_MAX_CHARS)[0],
            error_code=exc.code,
        )
        audit.record(
            db,
            action=AuditAction.AI_DOCUMENT_SUMMARY,
            actor=user,
            outcome=AuditOutcome.error,
            resource_type="document",
            resource_id=document.id,
            patient_id=user.id,
            details={"status": exc.code},
            ip_address=ip_address,
        )
        db.commit()
        raise

    summary = result.summary
    document.ai_summary = summary.model_dump(mode="json")
    document.ai_summary_generated_at = summary.generated_at
    interaction = record_interaction(
        db,
        user=user,
        kind=AIKind.document_summary,
        prompt_version=SUMMARY_PROMPT_VERSION,
        status=AIStatus.ok,
        latency_ms=result.outcome.latency_ms,
        input_text=result.analysed_text,
        output=result.stats,
        model=result.outcome.model,
    )
    audit.record(
        db,
        action=AuditAction.AI_DOCUMENT_SUMMARY,
        actor=user,
        resource_type="document",
        resource_id=document.id,
        patient_id=user.id,
        details={
            "status": "ok",
            "items_total": summary.grounding.items_total,
            "items_rejected": summary.grounding.items_rejected,
            "interaction_id": interaction.id,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(document)
    return DocumentDetailOut.model_validate(document)
