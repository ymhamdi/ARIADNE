"""Password hashing (bcrypt) and access tokens (JWT, HS256)."""

from __future__ import annotations

import re
import secrets
from datetime import timedelta
from typing import Any

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.time import utcnow

TOKEN_ISSUER = "wassel-care"  # noqa: S105 - JWT issuer name, not a secret
PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_BYTES = 72  # bcrypt limit (bcrypt >= 5 raises instead of truncating)

_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)
_DIGIT = re.compile(r"\d")


def validate_password_strength(password: str) -> str:
    """Raise ``ValueError`` (French message) when the password policy is not met."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(
            f"Le mot de passe doit contenir au moins {PASSWORD_MIN_LENGTH} caractères."
        )
    if len(password.encode("utf-8")) > PASSWORD_MAX_BYTES:
        raise ValueError("Le mot de passe est trop long (72 octets maximum).")
    if not _LETTER.search(password) or not _DIGIT.search(password):
        raise ValueError("Le mot de passe doit contenir au moins une lettre et un chiffre.")
    return password


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if len(raw) > PASSWORD_MAX_BYTES:
        raise ValueError("password longer than 72 bytes")
    rounds = get_settings().bcrypt_rounds
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=rounds)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:
        return False


# A valid bcrypt hash of a random value: used to spend comparable time when the
# e-mail is unknown, so response timing does not reveal which accounts exist.
_DUMMY_HASH: str | None = None


def dummy_verify(password: str) -> None:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password(secrets.token_urlsafe(16))
    verify_password(password, _DUMMY_HASH)


def create_access_token(user_id: int, role: str, token_version: int) -> tuple[str, int]:
    """Return ``(jwt, expires_in_seconds)`` for the given user."""
    settings = get_settings()
    now = utcnow()
    expires_in = settings.jwt_expire_minutes * 60
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "ver": token_version,
        "iss": TOKEN_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
        "jti": secrets.token_hex(8),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and verify a token. Raises ``jwt.InvalidTokenError`` subclasses on failure."""
    settings = get_settings()
    return jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        issuer=TOKEN_ISSUER,
        options={"require": ["exp", "iat", "sub", "iss"]},
    )
