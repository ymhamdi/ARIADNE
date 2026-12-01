"""AI service status (any signed-in role)."""

from __future__ import annotations

from fastapi import APIRouter

from app.ai import client as ai_client
from app.api.deps import CurrentUser
from app.schemas.navigator import AIStatusOut

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status", response_model=AIStatusOut, summary="État du service d'IA local")
async def ai_status(_: CurrentUser) -> AIStatusOut:
    return await ai_client.status()
