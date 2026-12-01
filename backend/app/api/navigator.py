"""AI Care Navigator (patients): free-text request (AI) or structured criteria (no AI)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ClientIP, DbSession, PatientUser
from app.schemas.common import ErrorEnvelope
from app.schemas.navigator import NavigatorResponse, NavigatorSearchIn
from app.services import navigator_service

router = APIRouter(prefix="/navigator", tags=["navigator"])

_AI_ERRORS = {
    502: {"model": ErrorEnvelope, "description": "ai_invalid_output"},
    503: {"model": ErrorEnvelope, "description": "ai_unavailable / ai_model_missing"},
    504: {"model": ErrorEnvelope, "description": "ai_timeout"},
}


@router.post(
    "/search",
    response_model=NavigatorResponse,
    responses=_AI_ERRORS,
    summary="Trouver un service de soins (texte libre avec IA, ou critères structurés sans IA)",
)
async def navigator_search(
    payload: NavigatorSearchIn, db: DbSession, user: PatientUser, ip: ClientIP
) -> NavigatorResponse:
    return await navigator_service.navigate(db, user, payload, ip_address=ip)
