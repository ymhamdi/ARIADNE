"""Encrypted storage contract (lead-owned)."""

from __future__ import annotations

import pytest

from app.core.errors import AppError
from app.services import storage


def test_files_are_encrypted_at_rest_and_roundtrip() -> None:
    secret = b"%PDF-1.7 compte rendu FICTIF - glycemie 1,05 g/L"
    name = storage.save_file(secret)
    assert len(name) == 36 and name.endswith(".bin")
    on_disk = storage.raw_encrypted_bytes(name)
    assert secret not in on_disk and b"glycemie" not in on_disk
    assert storage.read_file(name) == secret
    storage.delete_file(name)
    with pytest.raises(AppError) as missing:
        storage.read_file(name)
    assert missing.value.status_code == 404
    storage.delete_file(name)  # idempotent


@pytest.mark.parametrize(
    "name", ["../../etc/passwd", "..\\secret.bin", "abc.bin", "A" * 32 + ".bin"]
)
def test_stored_names_are_validated(name: str) -> None:
    with pytest.raises(AppError) as invalid:
        storage.read_file(name)
    assert invalid.value.code == "invalid_stored_filename"
