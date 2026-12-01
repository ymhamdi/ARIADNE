"""Consultation preparations (patients, own data only)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import ClientIP, DbSession, PatientUser
from app.schemas.common import ErrorEnvelope
from app.schemas.preparations import PreparationCreate, PreparationOut, PreparationUpdate
from app.services import preparation_service

router = APIRouter(prefix="/preparations", tags=["preparations"])


@router.get("", response_model=list[PreparationOut], summary="Mes préparations de consultation")
def list_preparations(db: DbSession, user: PatientUser) -> list[PreparationOut]:
    return preparation_service.list_preparations(db, user)


@router.post(
    "",
    response_model=PreparationOut,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorEnvelope}},
    summary="Créer une préparation (brouillon, sans appel à l'IA)",
)
def create_preparation(
    payload: PreparationCreate, db: DbSession, user: PatientUser
) -> PreparationOut:
    return preparation_service.create_preparation(db, user, payload)


@router.get(
    "/{preparation_id}", response_model=PreparationOut, responses={404: {"model": ErrorEnvelope}}
)
def get_preparation(preparation_id: int, db: DbSession, user: PatientUser) -> PreparationOut:
    return preparation_service.get_preparation(db, user, preparation_id)


@router.patch(
    "/{preparation_id}",
    response_model=PreparationOut,
    responses={404: {"model": ErrorEnvelope}, 409: {"model": ErrorEnvelope}},
)
def update_preparation(
    preparation_id: int, payload: PreparationUpdate, db: DbSession, user: PatientUser
) -> PreparationOut:
    return preparation_service.update_preparation(db, user, preparation_id, payload)


@router.delete(
    "/{preparation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorEnvelope}},
)
def delete_preparation(preparation_id: int, db: DbSession, user: PatientUser) -> Response:
    preparation_service.delete_preparation(db, user, preparation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{preparation_id}/generate",
    response_model=PreparationOut,
    responses={
        404: {"model": ErrorEnvelope},
        409: {"model": ErrorEnvelope, "description": "preparation_inputs_empty"},
        502: {"model": ErrorEnvelope, "description": "ai_invalid_output"},
        503: {"model": ErrorEnvelope, "description": "ai_unavailable / ai_model_missing"},
        504: {"model": ErrorEnvelope, "description": "ai_timeout"},
    },
    summary="Organiser les informations du patient avec l'IA (brouillon validé)",
)
async def generate_preparation(
    preparation_id: int,
    db: DbSession,
    user: PatientUser,
    ip: ClientIP,
    overwrite: Annotated[bool, Query()] = False,
) -> PreparationOut:
    return await preparation_service.generate_preparation(
        db, user, preparation_id, overwrite=overwrite, ip_address=ip
    )
