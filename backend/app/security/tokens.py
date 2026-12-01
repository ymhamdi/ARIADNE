"""JWT access token creation and verification."""

from datetime import timedelta
from typing import Any
from uuid import UUID

import jwt
from jwt import InvalidTokenError

from app.core.config import get_settings
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.ids import new_uuid
from app.shared.time import utc_now


def create_access_token(
    *,
    user_id: UUID,
    memberships_version: int = 1,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT containing minimal identity claims (never PHI)."""
    settings = get_settings()
    now = utc_now()
    exp = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": str(new_uuid()),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "memberships_version": memberships_version,
        "token_type": "access",
    }
    return str(jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm))


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate an access JWT, raising WaselCareError on failure."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except InvalidTokenError as exc:
        raise WaselCareError(
            status_code=401,
            code=ErrorCode.AUTH_TOKEN_INVALID,
            message="Invalid or expired access token.",
        ) from exc

    if payload.get("token_type") != "access" or not payload.get("sub"):
        raise WaselCareError(
            status_code=401,
            code=ErrorCode.AUTH_TOKEN_INVALID,
            message="Malformed access token payload.",
        )
    return dict(payload)
