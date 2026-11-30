"""Administration (admin role only). Never returns medical content."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import AdminUser, ClientIP, DbSession, PageParams
from app.api.directory import CenterFilters
from app.models.enums import AuditOutcome, Role
from app.schemas.admin import AdminStats, AuditLogOut, DoctorVerificationIn, UserActiveIn
from app.schemas.auth import UserOut
from app.schemas.common import Page
from app.schemas.directory import (
    CenterCreate,
    CenterOut,
    CenterUpdate,
    CenterVerificationIn,
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
)
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["admin"])

_NO_CONTENT = {"status_code": status.HTTP_204_NO_CONTENT, "response_class": Response}


@router.get("/stats", response_model=AdminStats, summary="Statistiques (compteurs uniquement)")
def stats(_admin: AdminUser, db: DbSession) -> AdminStats:
    return admin_service.compute_stats(db)


@router.get("/users", response_model=Page[UserOut], summary="Comptes utilisateurs")
def list_users(
    _admin: AdminUser,
    db: DbSession,
    page: PageParams,
    role: Role | None = None,
    q: Annotated[str | None, Query(max_length=100, description="Nom ou e-mail")] = None,
    is_active: bool | None = None,
) -> Page[UserOut]:
    return admin_service.list_users(
        db, role=role, q=q, is_active=is_active, limit=page.limit, offset=page.offset
    )


@router.patch("/users/{user_id}", response_model=UserOut, summary="Activer / désactiver un compte")
def update_user(
    user_id: int, payload: UserActiveIn, admin: AdminUser, db: DbSession, ip: ClientIP
) -> UserOut:
    return admin_service.set_user_active(db, admin, user_id, payload, ip_address=ip)


@router.post(
    "/doctors/{user_id}/verification", response_model=UserOut, summary="Vérifier un médecin"
)
def verify_doctor(
    user_id: int, payload: DoctorVerificationIn, admin: AdminUser, db: DbSession, ip: ClientIP
) -> UserOut:
    return admin_service.set_doctor_verification(db, admin, user_id, payload, ip_address=ip)


@router.get("/centers", response_model=Page[CenterOut], summary="Établissements (gestion)")
def list_centers(
    _admin: AdminUser,
    db: DbSession,
    filters: CenterFilters,
    page: PageParams,
    include_inactive: bool = False,
) -> Page[CenterOut]:
    return admin_service.list_centers_admin(
        db, filters, include_inactive=include_inactive, limit=page.limit, offset=page.offset
    )


@router.post(
    "/centers",
    response_model=CenterOut,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter un établissement",
)
def create_center(
    payload: CenterCreate, admin: AdminUser, db: DbSession, ip: ClientIP
) -> CenterOut:
    return admin_service.create_center(db, admin, payload, ip_address=ip)


@router.put("/centers/{center_id}", response_model=CenterOut, summary="Remplacer un établissement")
def update_center(
    center_id: int, payload: CenterUpdate, admin: AdminUser, db: DbSession, ip: ClientIP
) -> CenterOut:
    return admin_service.update_center(db, admin, center_id, payload, ip_address=ip)


@router.delete("/centers/{center_id}", **_NO_CONTENT, summary="Désactiver un établissement")
def deactivate_center(center_id: int, admin: AdminUser, db: DbSession, ip: ClientIP) -> Response:
    admin_service.deactivate_center(db, admin, center_id, ip_address=ip)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/centers/{center_id}/verification",
    response_model=CenterOut,
    summary="Statut de vérification d'un établissement",
)
def verify_center(
    center_id: int, payload: CenterVerificationIn, admin: AdminUser, db: DbSession, ip: ClientIP
) -> CenterOut:
    return admin_service.set_center_verification(db, admin, center_id, payload, ip_address=ip)


@router.post(
    "/centers/{center_id}/services",
    response_model=ServiceOut,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter un service",
)
def create_service(
    center_id: int, payload: ServiceCreate, admin: AdminUser, db: DbSession, ip: ClientIP
) -> ServiceOut:
    return admin_service.create_service(db, admin, center_id, payload, ip_address=ip)


@router.put("/services/{service_id}", response_model=ServiceOut, summary="Remplacer un service")
def update_service(
    service_id: int, payload: ServiceUpdate, admin: AdminUser, db: DbSession, ip: ClientIP
) -> ServiceOut:
    return admin_service.update_service(db, admin, service_id, payload, ip_address=ip)


@router.delete("/services/{service_id}", **_NO_CONTENT, summary="Désactiver un service")
def deactivate_service(service_id: int, admin: AdminUser, db: DbSession, ip: ClientIP) -> Response:
    admin_service.deactivate_service(db, admin, service_id, ip_address=ip)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/audit", response_model=Page[AuditLogOut], summary="Journal d'audit")
def list_audit(
    _admin: AdminUser,
    db: DbSession,
    page: PageParams,
    action: Annotated[str | None, Query(max_length=64)] = None,
    actor_id: int | None = None,
    patient_id: int | None = None,
    outcome: AuditOutcome | None = None,
) -> Page[AuditLogOut]:
    return admin_service.list_audit(
        db,
        action=action,
        actor_id=actor_id,
        patient_id=patient_id,
        outcome=outcome,
        limit=page.limit,
        offset=page.offset,
    )
