"""Aggregates every domain router under ``/api`` (prefix applied in ``app.main``)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    admin,
    ai,
    audit,
    auth,
    care,
    consultations,
    directory,
    document_ai,
    documents,
    health,
    navigator,
    preparations,
    shared,
    sharing,
    users,
)

api_router = APIRouter()
for _module in (
    health,
    auth,
    users,
    directory,
    navigator,
    ai,
    documents,
    document_ai,
    preparations,
    consultations,
    care,
    sharing,
    shared,
    audit,
    admin,
):
    api_router.include_router(_module.router)
