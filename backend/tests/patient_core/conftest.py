"""Fixtures for `patient_core` unit, RBAC, and contract tests."""

from collections.abc import Generator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.events.bus import get_event_bus
from app.main import create_app
from app.modules.organizations.models import (
    CareTeamMembership,
    Organization,
    OrganizationMembership,
)
from app.modules.patient_core import models as _patient_core_models  # noqa: F401
from app.modules.patient_core.events import register_patient_core_event_handlers
from app.modules.patient_core.router import router as patient_core_router
from app.security.models import PatientAccessGrant, User
from app.security.passwords import hash_password
from app.security.tokens import create_access_token
from app.shared.enums import ActorRole, DataCategory, GrantStatus, GrantType, OrganizationType


@pytest.fixture()
def pc_client(db_session: Session) -> Generator[TestClient, None, None]:
    """TestClient with `patient_core_router` mounted and event handlers registered."""
    settings = get_settings()
    app = create_app()
    app.include_router(patient_core_router, prefix=settings.api_v1_prefix)

    bus = get_event_bus()
    bus.clear()
    register_patient_core_event_handlers(bus)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    bus.clear()


def create_user(db_session: Session, *, email: str, display_name: str) -> User:
    user = User(
        email=email,
        password_hash=hash_password("SyntheticPass123!"),
        display_name=display_name,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def create_org_and_membership(
    db_session: Session,
    *,
    user_id: UUID,
    role: ActorRole,
    org_name: str = "Clinique Carthage Synthetic",
    org_type: OrganizationType = OrganizationType.CLINIC,
) -> Organization:
    org = Organization(name=org_name, org_type=org_type.value, city="Tunis")
    db_session.add(org)
    db_session.flush()
    membership = OrganizationMembership(
        user_id=user_id,
        organization_id=org.id,
        role=role.value,
        status="active",
    )
    db_session.add(membership)
    db_session.commit()
    db_session.refresh(org)
    return org


def add_care_team(
    db_session: Session,
    *,
    patient_id: UUID | str,
    clinician_user_id: UUID,
    organization_id: UUID,
    allowed_categories: list[DataCategory],
) -> CareTeamMembership:
    row = CareTeamMembership(
        patient_id=UUID(str(patient_id)),
        clinician_user_id=clinician_user_id,
        organization_id=organization_id,
        relationship_role="attending_clinician",
        allowed_categories=[c.value for c in allowed_categories],
        status="active",
    )
    db_session.add(row)
    db_session.commit()
    db_session.refresh(row)
    return row


def add_caregiver_grant(
    db_session: Session,
    *,
    patient_id: UUID | str,
    grantee_user_id: UUID,
    granted_by_user_id: UUID,
    data_categories: list[DataCategory],
    permitted_actions: list[str],
) -> PatientAccessGrant:
    grant = PatientAccessGrant(
        patient_id=UUID(str(patient_id)),
        created_by_user_id=granted_by_user_id,
        grantee_user_id=grantee_user_id,
        grant_type=GrantType.CAREGIVER_DELEGATION.value,
        data_categories=[c.value for c in data_categories],
        permitted_actions=permitted_actions,
        purpose="caregiver_support",
        status=GrantStatus.ACTIVE.value,
    )
    db_session.add(grant)
    db_session.commit()
    db_session.refresh(grant)
    return grant


def make_headers(
    user_id: UUID,
    *,
    role: ActorRole,
    org_id: UUID | None = None,
) -> dict[str, str]:
    token = create_access_token(user_id=user_id)
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Active-Role": role.value,
    }
    if org_id is not None:
        headers["X-Organization-Id"] = str(org_id)
    return headers
