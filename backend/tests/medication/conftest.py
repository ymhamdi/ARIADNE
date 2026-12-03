"""Fixtures for `medication` unit, RBAC, and contract tests."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.db import get_db
from app.events.bus import get_event_bus
from app.main import create_app
from app.modules.medication import models as _medication_models  # noqa: F401
from app.modules.medication.events import register_medication_event_handlers
from app.modules.medication.router import router as medication_router
from app.modules.patient_core import models as _patient_core_models  # noqa: F401
from app.modules.patient_core.events import register_patient_core_event_handlers
from app.modules.patient_core.router import router as patient_core_router


@pytest.fixture()
def med_client(db_session: Session) -> Generator[TestClient, None, None]:
    """TestClient with `patient_core` + `medication` routers and event handlers."""
    settings = get_settings()
    app = create_app()
    app.include_router(patient_core_router, prefix=settings.api_v1_prefix)
    app.include_router(medication_router, prefix=settings.api_v1_prefix)

    session_factory = sessionmaker(
        bind=db_session.get_bind(),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    bus = get_event_bus()
    bus.clear()
    register_patient_core_event_handlers(bus, session_factory=session_factory)
    register_medication_event_handlers(bus, session_factory=session_factory)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    bus.clear()
