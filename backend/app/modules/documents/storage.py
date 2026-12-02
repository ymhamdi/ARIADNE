"""Private object storage abstraction and media validation for `documents`."""

import hashlib
from pathlib import Path, PurePosixPath
from typing import Protocol

from app.core.config import get_settings
from app.shared.errors import ErrorCode, WaselCareError

ALLOWED_MIME_TYPES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
    }
)

_MIME_ALIASES: dict[str, str] = {
    "image/jpg": "image/jpeg",
    "image/pjpeg": "image/jpeg",
}


def compute_sha256(data: bytes) -> str:
    """Return hex-encoded SHA-256 checksum of `data`."""
    return hashlib.sha256(data).hexdigest()


def detect_and_validate_media_type(data: bytes, declared_mime: str | None) -> str:
    """Validate uploaded bytes against magic-byte signatures and MIME allowlist."""
    if data.startswith(b"%PDF-"):
        detected = "application/pdf"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        detected = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        detected = "image/jpeg"
    else:
        raise WaselCareError(
            status_code=415,
            code=ErrorCode.UNSUPPORTED_MEDIA_TYPE,
            message="Unsupported file content; only PDF, PNG, and JPEG documents are accepted",
        )

    if declared_mime:
        normalized = declared_mime.split(";")[0].strip().lower()
        normalized = _MIME_ALIASES.get(normalized, normalized)
        if normalized and normalized != "application/octet-stream":
            if normalized not in ALLOWED_MIME_TYPES or normalized != detected:
                raise WaselCareError(
                    status_code=415,
                    code=ErrorCode.UNSUPPORTED_MEDIA_TYPE,
                    message=(
                        f"Declared media type '{declared_mime}' does not match "
                        f"detected content '{detected}'"
                    ),
                )

    return detected


class ObjectStorageProtocol(Protocol):
    """Storage backend contract for private document bytes."""

    def save_bytes(self, storage_key: str, data: bytes) -> str:
        """Persist `data` under `storage_key` and return the canonical key."""

    def read_bytes(self, storage_key: str) -> bytes:
        """Read and return raw bytes for `storage_key`."""

    def delete(self, storage_key: str) -> None:
        """Delete stored object at `storage_key` if it exists."""


class LocalPrivateObjectStorage:
    """Local filesystem private storage with strict path-traversal protection."""

    def __init__(self, root_dir: Path | None = None) -> None:
        base = root_dir if root_dir is not None else get_settings().local_storage_path
        self._root = base.resolve()

    @property
    def root(self) -> Path:
        return self._root

    def _resolve_safe_path(self, storage_key: str) -> Path:
        if not storage_key or storage_key.startswith("/") or "\\" in storage_key:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Invalid storage key",
            )
        posix = PurePosixPath(storage_key)
        if posix.is_absolute() or ".." in posix.parts:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Invalid storage key path",
            )
        candidate = (self._root / Path(*posix.parts)).resolve()
        try:
            candidate.relative_to(self._root)
        except ValueError as exc:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Storage path escapes private vault root",
            ) from exc
        return candidate

    def save_bytes(self, storage_key: str, data: bytes) -> str:
        target = self._resolve_safe_path(storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return storage_key

    def read_bytes(self, storage_key: str) -> bytes:
        target = self._resolve_safe_path(storage_key)
        if not target.is_file():
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Stored document binary not found",
            )
        return target.read_bytes()

    def delete(self, storage_key: str) -> None:
        target = self._resolve_safe_path(storage_key)
        if target.is_file():
            target.unlink()
