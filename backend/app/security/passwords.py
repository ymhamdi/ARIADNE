"""Password and high-entropy token hashing utilities.

Uses `argon2-cffi` when installed and falls back cleanly to Python stdlib `hashlib.scrypt`
so local tests and environments without compiled C extensions stay cryptographically strong.
"""

import base64
import hashlib
import hmac
import secrets

try:
    from argon2 import PasswordHasher as _Argon2Hasher
    from argon2.exceptions import VerifyMismatchError as _Argon2Mismatch
except ImportError:  # pragma: no cover - exercised when argon2-cffi is absent
    _Argon2Hasher = None  # type: ignore[assignment, misc]
    _Argon2Mismatch = Exception  # type: ignore[assignment, misc]

_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1


def hash_password(plain_password: str) -> str:
    """Hash a password using Argon2id (preferred) or salted scrypt."""
    if _Argon2Hasher is not None:
        return str(_Argon2Hasher().hash(plain_password))

    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        plain_password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=32,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    digest_b64 = base64.b64encode(digest).decode("ascii")
    return f"$scrypt$n={_SCRYPT_N}$r={_SCRYPT_R}$p={_SCRYPT_P}${salt_b64}${digest_b64}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 or scrypt hash."""
    if stored_hash.startswith("$argon2"):
        if _Argon2Hasher is None:
            return False
        try:
            return bool(_Argon2Hasher().verify(stored_hash, plain_password))
        except _Argon2Mismatch:
            return False

    if stored_hash.startswith("$scrypt$"):
        parts = stored_hash.split("$")
        if len(parts) != 7:
            return False
        try:
            n = int(parts[2].split("=")[1])
            r = int(parts[3].split("=")[1])
            p = int(parts[4].split("=")[1])
            salt = base64.b64decode(parts[5].encode("ascii"))
            expected = base64.b64decode(parts[6].encode("ascii"))
        except (ValueError, IndexError):
            return False
        derived = hashlib.scrypt(
            plain_password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)

    return False


def generate_opaque_token() -> str:
    """Generate a URL-safe high-entropy opaque token."""
    return secrets.token_urlsafe(32)


def hash_opaque_token(raw_token: str, pepper: str) -> str:
    """Hash a refresh/invitation/verification token with HMAC-SHA256."""
    return hmac.new(
        pepper.encode("utf-8"),
        raw_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
