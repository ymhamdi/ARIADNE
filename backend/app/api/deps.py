"""FastAPI dependencies: database session, authentication, role guards, pagination."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.services import audit

_bearer = HTTPBearer(auto_error=False, description="JWT obtenu via /api/auth/login")
_WWW_AUTH = {"WWW-Authenticate": "Bearer"}

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    """Authenticate the request from its Bearer token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(401, "not_authenticated", "Authentification requise.", headers=_WWW_AUTH)
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            401, "token_expired", "Votre session a expiré, reconnectez-vous.", headers=_WWW_AUTH
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError(
            401, "invalid_token", "Jeton d'authentification invalide.", headers=_WWW_AUTH
        ) from exc
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AppError(
            401, "invalid_token", "Jeton d'authentification invalide.", headers=_WWW_AUTH
        ) from exc
    user = db.get(User, user_id)
    if user is None or payload.get("ver", 0) != user.token_version:
        raise AppError(
            401, "invalid_token", "Jeton d'authentification invalide.", headers=_WWW_AUTH
        )
    if not user.is_active:
        raise AppError(403, "account_disabled", "Ce compte est désactivé.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role) -> Callable[..., User]:
    """Dependency factory: allow only the given roles (403 otherwise).

    Every refusal is audited (``access.denied``, reason ``role_not_allowed``, method and path —
    ids only, never a query string — as ``attempted_action``): e.g. an administrator probing a
    patient-data endpoint leaves a trace.
    """

    def _guard(user: CurrentUser, db: DbSession, request: Request) -> User:
        if user.role not in roles:
            audit.record_denied(
                db,
                actor=user,
                reason="role_not_allowed",
                attempted_action=f"{request.method} {request.url.path}",
                ip_address=client_ip(request),
            )
            raise AppError(
                403, "forbidden_role", "Cette action n'est pas autorisée pour votre rôle."
            )
        return user

    return _guard


PatientUser = Annotated[User, Depends(require_roles(Role.patient))]
GranteeUser = Annotated[User, Depends(require_roles(Role.doctor, Role.caregiver))]
AdminUser = Annotated[User, Depends(require_roles(Role.admin))]


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


ClientIP = Annotated[str | None, Depends(client_ip)]


class Pagination:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> None:
        self.limit = limit
        self.offset = offset


PageParams = Annotated[Pagination, Depends()]
