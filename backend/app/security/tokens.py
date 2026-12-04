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


def create_clinician_share_token(
    *,
    clinician_user_id: UUID,
    organization_id: UUID,
    suggested_categories: list[str],
    expires_delta: timedelta | None = None,
) -> tuple[str, Any]:
    """Create a short-lived signed QR token for clinician-to-patient record sharing (no PHI)."""
    settings = get_settings()
    now = utc_now()
    exp = now + (expires_delta or timedelta(minutes=15))
    payload: dict[str, Any] = {
        "sub": str(clinician_user_id),
        "org_id": str(organization_id),
        "categories": suggested_categories,
        "jti": str(new_uuid()),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "token_type": "clinician_share_qr",
    }
    token = str(jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm))
    return token, exp


def decode_clinician_share_token(token: str) -> dict[str, Any]:
    """Decode and validate a clinician share QR token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except InvalidTokenError as exc:
        raise WaselCareError(
            status_code=400,
            code=ErrorCode.VALIDATION_ERROR,
            message="Invalid or expired doctor share QR token.",
        ) from exc

    if (
        payload.get("token_type") != "clinician_share_qr"
        or not payload.get("sub")
        or not payload.get("org_id")
    ):
        raise WaselCareError(
            status_code=400,
            code=ErrorCode.VALIDATION_ERROR,
            message="Malformed doctor share QR token.",
        )
    return dict(payload)
