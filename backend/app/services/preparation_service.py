"""Consultation preparations: CRUD (patient-owned) + AI generation of a validated draft.

Provenance rules enforced here (docs/ARCHITECTURE.md §5.3):
* AI drafts contain only validated items (see ``app.ai.preparation``); ``validation`` keeps the
  counts and warnings; ``ai_meta`` records model / prompt version / latency.
* Patient edits (PATCH ``content``): an existing item keeps its server-side origin, refs and
  quote, and gets ``edited=true`` once its text changes; an unknown item is a new patient item
  (origin ``patient``, no refs) whatever the client sent.
* ``ready`` means "reviewed by the patient": it needs content, and regenerating over the content
  puts the preparation back to ``draft``. Only ready preparations can be shared.
"""

from __future__ import annotations

import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import preparation as ai_preparation
from app.ai.client import AIError
from app.ai.preparation import ConsultationInput, DocumentInput
from app.ai.prompts import PREPARATION_PROMPT_VERSION
from app.ai.tracking import record_interaction
from app.core.errors import AppError
from app.core.taxonomy import specialty_name_fr
from app.core.time import TUNIS_TZ, utcnow
from app.models.enums import AIKind, AIStatus, AuditOutcome, PreparationStatus, PrepOrigin
from app.models.records import Appointment, Consultation, ConsultationPreparation, MedicalDocument
from app.models.user import User
from app.schemas.common import AIMeta
from app.schemas.preparations import (
    PreparationContent,
    PreparationCreate,
    PreparationInputs,
    PreparationOut,
    PreparationUpdate,
    PrepItem,
)
from app.services import audit
from app.services.audit import AuditAction

_ITEM_SECTIONS = ("symptoms", "history", "questions", "to_communicate", "gaps")


# --------------------------------------------------------------------------------------------
# Ownership helpers
# --------------------------------------------------------------------------------------------


def _owned_preparation(db: Session, user: User, preparation_id: int) -> ConsultationPreparation:
    prep = db.get(ConsultationPreparation, preparation_id)
    if prep is None or prep.patient_id != user.id:
        raise AppError(404, "preparation_not_found", "Préparation introuvable.")
    return prep


def _require_owned(db: Session, user: User, model: Any, ids: list[int], code: str, label: str):
    if not ids:
        return
    found = set(db.scalars(select(model.id).where(model.id.in_(ids), model.patient_id == user.id)))
    if set(ids) - found:
        raise AppError(404, code, f"{label} introuvable.")


def _check_references(
    db: Session, user: User, inputs: PreparationInputs | None, appointment_id: int | None
) -> None:
    if appointment_id is not None:
        _require_owned(
            db, user, Appointment, [appointment_id], "appointment_not_found", "Rendez-vous"
        )
    if inputs is not None:
        _require_owned(
            db, user, MedicalDocument, inputs.document_ids, "document_not_found", "Document"
        )
        _require_owned(
            db,
            user,
            Consultation,
            inputs.consultation_ids,
            "consultation_not_found",
            "Consultation",
        )


def _out(prep: ConsultationPreparation) -> PreparationOut:
    return PreparationOut.model_validate(prep)


# --------------------------------------------------------------------------------------------
# CRUD
# --------------------------------------------------------------------------------------------


def list_preparations(db: Session, user: User) -> list[PreparationOut]:
    rows = db.scalars(
        select(ConsultationPreparation)
        .where(ConsultationPreparation.patient_id == user.id)
        .order_by(ConsultationPreparation.updated_at.desc(), ConsultationPreparation.id.desc())
    ).all()
    return [_out(prep) for prep in rows]


def create_preparation(db: Session, user: User, payload: PreparationCreate) -> PreparationOut:
    _check_references(db, user, payload.inputs, payload.appointment_id)
    prep = ConsultationPreparation(
        patient_id=user.id,
        title=payload.title,
        appointment_id=payload.appointment_id,
        status=PreparationStatus.draft,
        inputs=payload.inputs.model_dump(mode="json"),
    )
    db.add(prep)
    db.commit()
    db.refresh(prep)
    return _out(prep)


def get_preparation(db: Session, user: User, preparation_id: int) -> PreparationOut:
    return _out(_owned_preparation(db, user, preparation_id))


def _known_items(*contents: dict[str, Any] | None) -> dict[str, PrepItem]:
    """Server-side items by id (current content first, then the AI draft)."""
    known: dict[str, PrepItem] = {}
    for raw in contents:
        if not raw:
            continue
        content = PreparationContent.model_validate(raw)
        items = [content.reason] if content.reason else []
        for section in _ITEM_SECTIONS:
            items += getattr(content, section)
        for item in items:
            known.setdefault(item.id, item)
    return known


def merge_patient_edit(
    incoming: PreparationContent, known: dict[str, PrepItem]
) -> PreparationContent:
    """Apply the provenance rules to patient-edited content (pure function)."""
    seen: set[str] = set()

    def fix(item: PrepItem) -> PrepItem:
        if item.id in seen:
            raise AppError(
                422,
                "validation_error",
                "Le contenu contient deux éléments avec le même identifiant.",
                details=[{"field": "content", "message": f"identifiant en double : {item.id}"}],
            )
        seen.add(item.id)
        previous = known.get(item.id)
        if previous is None:
            return PrepItem(id=item.id, text=item.text, origin=PrepOrigin.patient, refs=[])
        return PrepItem(
            id=item.id,
            text=item.text,
            origin=previous.origin,
            refs=previous.refs,
            quote=previous.quote,
            edited=previous.edited or item.text != previous.text,
        )

    return PreparationContent(
        summary=incoming.summary,
        reason=fix(incoming.reason) if incoming.reason else None,
        symptoms=[fix(i) for i in incoming.symptoms],
        history=[fix(i) for i in incoming.history],
        questions=[fix(i) for i in incoming.questions],
        to_communicate=[fix(i) for i in incoming.to_communicate],
        gaps=[fix(i) for i in incoming.gaps],
    )


def update_preparation(
    db: Session, user: User, preparation_id: int, payload: PreparationUpdate
) -> PreparationOut:
    prep = _owned_preparation(db, user, preparation_id)
    fields = payload.model_fields_set
    if "appointment_id" in fields:
        _check_references(db, user, None, payload.appointment_id)
        prep.appointment_id = payload.appointment_id
    if "inputs" in fields and payload.inputs is not None:
        _check_references(db, user, payload.inputs, None)
        prep.inputs = payload.inputs.model_dump(mode="json")
    if "title" in fields and payload.title is not None:
        prep.title = payload.title
    if "content" in fields:
        if payload.content is None:
            prep.content = None
            prep.status = PreparationStatus.draft
        else:
            merged = merge_patient_edit(payload.content, _known_items(prep.content, prep.ai_draft))
            prep.content = merged.model_dump(mode="json")
    if "status" in fields and payload.status is not None:
        if payload.status == PreparationStatus.ready and not prep.content:
            raise AppError(
                409,
                "preparation_empty",
                "Générez ou rédigez le contenu de la préparation, puis relisez-le, avant de la "
                "marquer comme prête.",
            )
        prep.status = payload.status
    db.commit()
    db.refresh(prep)
    return _out(prep)


def delete_preparation(db: Session, user: User, preparation_id: int) -> None:
    prep = _owned_preparation(db, user, preparation_id)
    db.delete(prep)  # grant links are removed by the ON DELETE CASCADE of the association table
    db.commit()


# --------------------------------------------------------------------------------------------
# AI generation
# --------------------------------------------------------------------------------------------


def _collect_material(
    db: Session, user: User, inputs: PreparationInputs
) -> tuple[list[DocumentInput], list[ConsultationInput], list[str]]:
    warnings: list[str] = []
    documents: list[DocumentInput] = []
    for doc_id in inputs.document_ids:
        doc = db.get(MedicalDocument, doc_id)
        if doc is None or doc.patient_id != user.id:
            warnings.append(f"Document D{doc_id} introuvable (supprimé ?) : ignoré.")
            continue
        documents.append(
            DocumentInput(
                doc.id, doc.title, doc.category.value, doc.document_date, doc.text_content
            )
        )
    consultations: list[ConsultationInput] = []
    for consultation_id in inputs.consultation_ids:
        row = db.get(Consultation, consultation_id)
        if row is None or row.patient_id != user.id:
            warnings.append(f"Consultation C{consultation_id} introuvable (supprimée ?) : ignorée.")
            continue
        label_parts = [
            specialty_name_fr(row.specialty_code),
            row.doctor_name or row.provider_name,
            row.center_name,
            "saisie par un professionnel"
            if row.source.value == "clinician"
            else "saisie par le patient",
        ]
        consultations.append(
            ConsultationInput(
                id=row.id,
                consulted_on=row.consulted_at.astimezone(TUNIS_TZ).date(),
                label=" — ".join(p for p in label_parts if p),
                reason=row.reason,
                notes=row.notes,
                outcome=row.outcome_summary,
            )
        )
    return documents, consultations, warnings


async def generate_preparation(
    db: Session,
    user: User,
    preparation_id: int,
    *,
    overwrite: bool = False,
    ip_address: str | None = None,
) -> PreparationOut:
    prep = _owned_preparation(db, user, preparation_id)
    inputs = PreparationInputs.model_validate(prep.inputs or {})
    documents, consultations, warnings = _collect_material(db, user, inputs)
    sources, budget_warnings = ai_preparation.build_sources(inputs, documents, consultations)
    if not sources:
        raise AppError(
            409,
            "preparation_inputs_empty",
            "Ajoutez au moins un motif, un symptôme, une question, une information, un document "
            "ou une consultation avant de lancer la génération.",
        )
    started = time.perf_counter()
    try:
        generation = await ai_preparation.generate(sources, warnings + budget_warnings)
    except AIError as exc:
        record_interaction(
            db,
            user=user,
            kind=AIKind.consultation_prep,
            prompt_version=PREPARATION_PROMPT_VERSION,
            status=exc.ai_status,
            latency_ms=int((time.perf_counter() - started) * 1000),
            input_text="\n".join(s.prompt_line for s in sources if s.sent),
            error_code=exc.code,
        )
        audit.record(
            db,
            action=AuditAction.AI_CONSULTATION_PREP,
            actor=user,
            outcome=AuditOutcome.error,
            resource_type="preparation",
            resource_id=prep.id,
            patient_id=user.id,
            details={"status": exc.code},
            ip_address=ip_address,
        )
        db.commit()
        raise

    draft = generation.content.model_dump(mode="json")
    prep.ai_draft = draft
    if not prep.content or overwrite:
        prep.content = generation.content.model_dump(mode="json")
        prep.status = PreparationStatus.draft  # new AI content must be reviewed again
    prep.ai_meta = AIMeta(
        model=generation.outcome.model,
        prompt_version=PREPARATION_PROMPT_VERSION,
        latency_ms=generation.outcome.latency_ms,
    ).model_dump()
    prep.validation = generation.validation.model_dump()
    prep.generated_at = utcnow()
    interaction = record_interaction(
        db,
        user=user,
        kind=AIKind.consultation_prep,
        prompt_version=PREPARATION_PROMPT_VERSION,
        status=AIStatus.ok,
        latency_ms=generation.outcome.latency_ms,
        input_text=generation.prompt_text,
        output=generation.stats,
        model=generation.outcome.model,
    )
    audit.record(
        db,
        action=AuditAction.AI_CONSULTATION_PREP,
        actor=user,
        resource_type="preparation",
        resource_id=prep.id,
        patient_id=user.id,
        details={
            "status": "ok",
            "items_total": generation.validation.items_total,
            "items_rejected": generation.validation.items_rejected,
            "overwrite": overwrite,
            "interaction_id": interaction.id,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(prep)
    return _out(prep)
