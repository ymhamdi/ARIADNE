"""The signed-in user's own account."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import ClientIP, CurrentUser, DbSession, require_roles
from app.models.enums import Role
from app.models.user import User
from app.schemas.auth import AccountDeleteIn, PasswordChangeIn, UserOut, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])

# Doctors and administrators are deactivated by an administrator instead (accountability).
SelfDeletableUser = Annotated[User, Depends(require_roles(Role.patient, Role.caregiver))]


@router.patch("/me", response_model=UserOut, summary="Modifier mon profil")
def update_me(payload: UserUpdate, user: CurrentUser, db: DbSession, ip: ClientIP) -> UserOut:
    return user_service.update_profile(db, user, payload, ip_address=ip)


@router.post(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Changer mon mot de passe (déconnecte les autres sessions)",
)
def change_password(
    payload: PasswordChangeIn, user: CurrentUser, db: DbSession, ip: ClientIP
) -> Response:
    user_service.change_password(db, user, payload, ip_address=ip)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Supprimer mon compte et toutes mes données",
)
def delete_me(
    payload: AccountDeleteIn, user: SelfDeletableUser, db: DbSession, ip: ClientIP
) -> Response:
    user_service.delete_account(db, user, payload, ip_address=ip)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
