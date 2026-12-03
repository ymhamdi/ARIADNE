"""Pytest fixtures providing isolated in-memory SQLite (or Postgres) sessions and TestClient."""

import os
from collections.abc import Generator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.ai import models as _ai_models  # noqa: F401
from app.core.db import Base, create_sqlite_test_engine, get_db
from app.events.bus import get_event_bus
from app.main import create_app
from app.modules.audit import models as _audit_models  # noqa: F401
from app.modules.cancer import models as _cancer_models  # noqa: F401
from app.modules.caregivers import models as _caregivers_models  # noqa: F401
from app.modules.condition_registry import models as _condition_registry_models  # noqa: F401
from app.modules.coordination import models as _coordination_models  # noqa: F401
from app.modules.diabetes import models as _diabetes_models  # noqa: F401
from app.modules.documents import models as _documents_models  # noqa: F401
from app.modules.medication import models as _medication_models  # noqa: F401
from app.modules.organizations import models as _org_models  # noqa: F401
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.patient_core import models as _patient_core_models  # noqa: F401
from app.security import models as _security_models  # noqa: F401
from app.security.models import User
from app.security.passwords import hash_password
from app.shared.enums import ActorRole, OrganizationType

SCHEMA_MAP = {
    "iam": None,
    "audit": None,
    "patient_core": None,
    "documents": None,
    "medication": None,
    "caregivers": None,
    "coordination": None,
    "condition_registry": None,
    "cancer": None,
    "diabetes": None,
    "ai_assistant": None,
}


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    test_db_url = os.getenv("TEST_DATABASE_URL")
    if test_db_url:
        engine = create_engine(test_db_url, pool_pre_ping=True)
    else:
        engine = create_sqlite_test_engine()
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    app = create_app()
    get_event_bus().clear()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_event_bus().clear()


@pytest.fixture()
def seed_admin_and_org(db_session: Session):
    """Helper factory creating a synthetic admin user and initial organization."""

    def _create(
        org_name: str = "Clinique Espoir Synthetic",
        org_type: OrganizationType = OrganizationType.CLINIC,
    ):
        admin_user = User(
            email="admin@waselcare.test",
            password_hash=hash_password("StrongPass123!"),
            display_name="Platform Admin",
        )
        org = Organization(name=org_name, org_type=org_type.value, city="Tunis")
        db_session.add_all([admin_user, org])
        db_session.flush()
        membership = OrganizationMembership(
            user_id=admin_user.id,
            organization_id=org.id,
            role=ActorRole.ADMIN.value,
        )
        db_session.add(membership)
        db_session.commit()
        return admin_user.id, org.id

    return _create


def auth_headers(
    token: str,
    *,
    role: ActorRole | None = None,
    org_id: UUID | None = None,
) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if role is not None:
        headers["X-Active-Role"] = role.value
    if org_id is not None:
        headers["X-Organization-Id"] = str(org_id)
    return headers
