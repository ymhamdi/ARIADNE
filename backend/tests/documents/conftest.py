"""Fixtures for `documents` unit, RBAC, and contract tests."""

import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.events.bus import get_event_bus
from app.main import create_app
from app.modules.documents import models as _documents_models  # noqa: F401
from app.modules.documents.dependencies import get_document_storage
from app.modules.documents.router import router as documents_router
from app.modules.documents.storage import LocalPrivateObjectStorage
from app.modules.patient_core import models as _patient_core_models  # noqa: F401
from app.modules.patient_core.events import register_patient_core_event_handlers
from app.modules.patient_core.router import router as patient_core_router

PDF_SAMPLE_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
PNG_SAMPLE_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
JPEG_SAMPLE_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01"


@pytest.fixture()
def vault_storage() -> Generator[LocalPrivateObjectStorage, None, None]:
    with tempfile.TemporaryDirectory(prefix="waselcare_vault_") as tmp_dir:
        yield LocalPrivateObjectStorage(root_dir=Path(tmp_dir) / "private_vault")


@pytest.fixture()
def doc_client(
    db_session: Session,
    vault_storage: LocalPrivateObjectStorage,
) -> Generator[TestClient, None, None]:
    """TestClient with `patient_core` + `documents` routers mounted and temp vault storage."""
    settings = get_settings()
    app = create_app()
    app.include_router(patient_core_router, prefix=settings.api_v1_prefix)
    app.include_router(documents_router, prefix=settings.api_v1_prefix)

    bus = get_event_bus()
    bus.clear()
    register_patient_core_event_handlers(bus)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_document_storage] = lambda: vault_storage
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    bus.clear()
