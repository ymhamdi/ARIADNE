"""Registration, login, logout and the current user."""

from __future__ import annotations

from fastapi import APIRouter, Response, status

from app.api.deps import ClientIP, CurrentUser, DbSession
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=TokenOut,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un compte patient, médecin ou aidant",
)
def register(payload: RegisterIn, db: DbSession, ip: ClientIP) -> TokenOut:
    return auth_service.register(db, payload, ip_address=ip)


@router.post("/login", response_model=TokenOut, summary="Se connecter")
def login(payload: LoginIn, db: DbSession, ip: ClientIP) -> TokenOut:
    return auth_service.login(db, payload, ip_address=ip)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Se déconnecter (journalisé)",
)
def logout(user: CurrentUser, db: DbSession, ip: ClientIP) -> Response:
    auth_service.logout(db, user, ip_address=ip)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut, summary="Utilisateur connecté")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
