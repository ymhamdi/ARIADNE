"""Private, encrypted file storage for medical documents (lead-owned contract).

* Files are encrypted at rest with Fernet (AES-128-CBC + HMAC-SHA256) using
  ``DOCUMENT_ENCRYPTION_KEY``; plaintext never touches the disk.
* Stored names are random (``<32 hex>.bin``), sharded by their first two characters, and
  validated before any filesystem access (no path traversal).
* ``STORAGE_DIR`` is never mounted as a static route: files are only served by API endpoints
  that check ownership or an active grant first.
"""

from __future__ import annotations

import os
import re
import secrets
import tempfile
from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.errors import AppError

_STORED_NAME = re.compile(r"^[0-9a-f]{32}\.bin$")


@lru_cache(maxsize=4)
def _fernet_for(key: str) -> Fernet:
    return Fernet(key.encode("ascii"))


def _fernet() -> Fernet:
    key = get_settings().document_encryption_key
    if not key:
        raise AppError(
            503,
            "storage_not_configured",
            "Le stockage chiffré n'est pas configuré (DOCUMENT_ENCRYPTION_KEY manquante).",
        )
    try:
        return _fernet_for(key)
    except (ValueError, TypeError) as exc:
        raise AppError(503, "storage_not_configured", "Clé de chiffrement invalide.") from exc


def _path_for(stored_filename: str) -> Path:
    if not _STORED_NAME.fullmatch(stored_filename):
        raise AppError(400, "invalid_stored_filename", "Nom de fichier stocké invalide.")
    root = Path(get_settings().storage_dir)
    return root / stored_filename[:2] / stored_filename


def save_file(content: bytes) -> str:
    """Encrypt and store ``content``; return the generated stored filename."""
    token = _fernet().encrypt(content)
    stored_filename = f"{secrets.token_hex(16)}.bin"
    path = _path_for(stored_filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(token)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return stored_filename


def read_file(stored_filename: str) -> bytes:
    """Return the decrypted content of a stored file."""
    path = _path_for(stored_filename)
    if not path.is_file():
        raise AppError(404, "file_not_found", "Fichier introuvable sur le serveur.")
    try:
        return _fernet().decrypt(path.read_bytes())
    except InvalidToken as exc:
        raise AppError(500, "storage_corrupted", "Le fichier ne peut pas être déchiffré.") from exc


def delete_file(stored_filename: str) -> None:
    """Remove a stored file (no error if it is already gone)."""
    _path_for(stored_filename).unlink(missing_ok=True)


def raw_encrypted_bytes(stored_filename: str) -> bytes:
    """The bytes as stored on disk (used by tests to prove encryption at rest)."""
    return _path_for(stored_filename).read_bytes()
