"""Consent-based sharing managed by the signed-in patient (docs/API.md §8)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import ClientIP, DbSession, PatientUser
from app.models.enums import GrantStatus
from app.models.sharing import AccessPermission
from app.schemas.sharing import DoctorSearchItem, GrantCreate, GrantOut, GrantUpdate
from app.services import sharing_service

router = APIRouter(prefix="/sharing", tags=["sharing"])


@router.get(
    "/doctors",
    response_model=list[DoctorSearchItem],
    summary="Rechercher un médecin vérifié (nom ou spécialité)",
)
def search_doctors(
    db: DbSession,
    _patient: PatientUser,
    q: Annotated[str, Query(min_length=2, max_length=100)],
) -> list[DoctorSearchItem]:
    return sharing_service.search_doctors(db, q)


@router.get("/grants", response_model=list[GrantOut], summary="Mes autorisations de partage")
def list_grants(
    db: DbSession, patient: PatientUser, status: GrantStatus | None = None
) -> list[AccessPermission]:
    return sharing_service.list_grants(db, patient, status)


@router.post("/grants", response_model=GrantOut, status_code=201, summary="Autoriser un accès")
def create_grant(
    data: GrantCreate, db: DbSession, patient: PatientUser, ip: ClientIP
) -> AccessPermission:
    return sharing_service.create_grant(db, patient, data, ip_address=ip)


@router.get("/grants/{grant_id}", response_model=GrantOut, summary="Détail d'une autorisation")
def get_grant(grant_id: int, db: DbSession, patient: PatientUser) -> AccessPermission:
    return sharing_service.get_grant(db, patient, grant_id)


@router.patch(
    "/grants/{grant_id}", response_model=GrantOut, summary="Modifier une autorisation active"
)
def update_grant(
    grant_id: int, data: GrantUpdate, db: DbSession, patient: PatientUser, ip: ClientIP
) -> AccessPermission:
    return sharing_service.update_grant(db, patient, grant_id, data, ip_address=ip)


@router.post(
    "/grants/{grant_id}/revoke",
    response_model=GrantOut,
    summary="Révoquer (effet immédiat sur la requête suivante)",
)
def revoke_grant(
    grant_id: int, db: DbSession, patient: PatientUser, ip: ClientIP
) -> AccessPermission:
    return sharing_service.revoke_grant(db, patient, grant_id, ip_address=ip)
