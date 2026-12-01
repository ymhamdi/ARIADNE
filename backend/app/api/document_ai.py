"""Grounded AI summary of a patient's own document."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ClientIP, DbSession, PatientUser
from app.schemas.common import ErrorEnvelope
from app.schemas.documents import DocumentDetailOut
from app.services import summary_service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post(
    "/{document_id}/summarize",
    response_model=DocumentDetailOut,
    responses={
        404: {"model": ErrorEnvelope, "description": "document_not_found"},
        409: {"model": ErrorEnvelope, "description": "no_text_available"},
        502: {"model": ErrorEnvelope, "description": "ai_invalid_output"},
        503: {"model": ErrorEnvelope, "description": "ai_unavailable / ai_model_missing"},
        504: {"model": ErrorEnvelope, "description": "ai_timeout"},
    },
    summary="Résumé IA vérifié (chaque point cite un extrait exact du document)",
)
async def summarize_document(
    document_id: int, db: DbSession, user: PatientUser, ip: ClientIP
) -> DocumentDetailOut:
    return await summary_service.summarize_document(db, user, document_id, ip_address=ip)
