"""Fixtures for Care Coordination tests — synthetic data only (AGENTS.md rule 5).

Run with:  pytest app/modules/coordination/tests
(`[tool.pytest.ini_options].testpaths` only lists `tests/`, owned by Member 1.)

Boundary note: no other module's `.models` is imported. Users are registered over HTTP,
organizations and care teams through `OrganizationService`, grants through the consent HTTP API.

Patient identity note: until Member 2 merges `patient_core`, the PolicyEngine's Phase 2 owner
resolver treats `patient_id == user_id`, so synthetic patients use their user id as patient id.
"""

from collections.abc import Generator
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import Base, get_db
from app.events.bus import InProcessEventBus, get_event_bus
from app.events.schemas import DomainEvent
from app.main import create_app
from app.modules.audit.service import AuditService
from app.modules.coordination import models as _coordination_models  # noqa: F401
from app.modules.coordination.dependencies import get_patient_core
from app.modules.coordination.mocks import MockPatientCoreService
from app.modules.coordination.router import router as coordination_router
from app.modules.coordination.service import EVENT_CARE_TASK_CREATED, CoordinationService
from app.modules.organizations.schemas import (
    CareTeamAssignmentCreate,
    OrganizationCreate,
    OrganizationMembershipCreate,
)
from app.modules.organizations.service import OrganizationService
from app.security.policy import PolicyEngine
from app.shared.enums import AccessPurpose, ActorRole, DataCategory, GrantType, OrganizationType
from app.shared.schemas import ActorContext
from app.shared.time import utc_now

SCHEMA_MAP = {
    schema: None
    for schema in (
        "iam", "audit", "patient_core", "documents", "medication", "caregivers",
        "coordination", "condition_registry", "cancer", "diabetes", "ai_assistant",
    )
}
PASSWORD = "SyntheticPass123!"
PURPOSE_BY_ROLE = {
    ActorRole.PATIENT: AccessPurpose.SELF_MANAGEMENT,
    ActorRole.CAREGIVER: AccessPurpose.CAREGIVER_SUPPORT,
    ActorRole.PHARMACIST: AccessPurpose.DISPENSING,
    ActorRole.CLINIC_STAFF: AccessPurpose.CARE_COORDINATION,
}


@dataclass
class Actor:
    user_id: UUID
    token: str
    role: ActorRole
    org_id: UUID | None = None

    @property
    def headers(self) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.token}", "X-Active-Role": self.role.value}
        if self.org_id is not None:
            headers["X-Organization-Id"] = str(self.org_id)
        return headers

    def context(self, request_id: str = "req_test") -> ActorContext:
        return ActorContext(
            user_id=self.user_id,
            active_role=self.role,
            organization_id=self.org_id,
            purpose=PURPOSE_BY_ROLE.get(self.role, AccessPurpose.TREATMENT),
            request_id=request_id,
        )


@dataclass
class World:
    """Synthetic coordination scenario around patient 'Salma Synthetic'."""

    patient: Actor
    other_patient: Actor
    doctor: Actor  # care team: profile, care_tasks, appointments
    doctor_profile_only: Actor  # care team without care_tasks
    doctor_other_clinic: Actor  # no relationship at all
    clinic_staff: Actor  # organization_share grant: profile + appointments
    pharmacist: Actor
    caregiver_view: Actor  # care_tasks + view_care_tasks
    caregiver_manage: Actor  # care_tasks + view_care_tasks + manage_care_tasks
    caregiver_appointments: Actor  # appointments + view_appointments
    caregiver_none: Actor  # no grant
    clinic_id: UUID

    @property
    def pid(self) -> UUID:
        return self.patient.user_id

    def url(self, resource: str, patient_id: UUID | None = None) -> str:
        return f"/api/v1/patients/{patient_id or self.pid}/{resource}"


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": SCHEMA_MAP},
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def patient_core() -> MockPatientCoreService:
    return MockPatientCoreService()


@pytest.fixture()
def client(
    db_session: Session, patient_core: MockPatientCoreService
) -> Generator[TestClient, None, None]:
    app = create_app()
    # Test-only mount; production registration is Member 1's one-line PR in api/v1/router.py.
    app.include_router(coordination_router, prefix="/api/v1")
    get_event_bus().clear()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_patient_core] = lambda: patient_core
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_event_bus().clear()


@pytest.fixture()
def captured_events(client: TestClient) -> list[DomainEvent]:
    events: list[DomainEvent] = []
    get_event_bus().subscribe(EVENT_CARE_TASK_CREATED, "coordination_test_capture", events.append)
    return events


def _register(client: TestClient, email: str, name: str, role: ActorRole) -> Actor:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": name},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    return Actor(user_id=UUID(body["user"]["id"]), token=body["access_token"], role=role)


def _grant(
    client: TestClient,
    patient: Actor,
    *,
    grant_type: GrantType,
    actions: list[str],
    categories: list[DataCategory],
    purpose: AccessPurpose,
    grantee_user: Actor | None = None,
    grantee_org_id: UUID | None = None,
) -> None:
    body: dict[str, object] = {
        "grant_type": grant_type.value,
        "permitted_actions": actions,
        "data_categories": [c.value for c in categories],
        "purpose": purpose.value,
        "valid_until": (utc_now() + timedelta(days=30)).isoformat(),
    }
    if grantee_user is not None:
        body["grantee_user_id"] = str(grantee_user.user_id)
    if grantee_org_id is not None:
        body["grantee_org_id"] = str(grantee_org_id)
    res = client.post(
        f"/api/v1/patients/{patient.user_id}/access-grants", headers=patient.headers, json=body
    )
    assert res.status_code == 201, res.text


def _caregiver_grant(
    client: TestClient,
    patient: Actor,
    caregiver: Actor,
    actions: list[str],
    categories: list[DataCategory],
) -> None:
    _grant(
        client,
        patient,
        grant_type=GrantType.CAREGIVER_DELEGATION,
        actions=actions,
        categories=categories,
        purpose=AccessPurpose.CAREGIVER_SUPPORT,
        grantee_user=caregiver,
    )


@pytest.fixture()
def world(client: TestClient, db_session: Session) -> World:
    reg = _register
    patient = reg(client, "salma.synthetic@example.test", "Salma Synthetic", ActorRole.PATIENT)
    other = reg(client, "hedi.synthetic@example.test", "Hedi Synthetic", ActorRole.PATIENT)
    doctor = reg(client, "dr.amel@example.test", "Dr Amel Synthetic", ActorRole.CLINICIAN)
    doc_profile = reg(client, "dr.sami@example.test", "Dr Sami Synthetic", ActorRole.CLINICIAN)
    doc_other = reg(client, "dr.ines@example.test", "Dr Ines Synthetic", ActorRole.CLINICIAN)
    staff = reg(client, "staff@example.test", "Staff Synthetic", ActorRole.CLINIC_STAFF)
    pharm = reg(client, "pharm@example.test", "Pharm Synthetic", ActorRole.PHARMACIST)
    cg_view = reg(client, "cg.view@example.test", "Caregiver View", ActorRole.CAREGIVER)
    cg_manage = reg(client, "cg.manage@example.test", "Caregiver Manage", ActorRole.CAREGIVER)
    cg_appt = reg(client, "cg.appt@example.test", "Caregiver Appt", ActorRole.CAREGIVER)
    cg_none = reg(client, "cg.none@example.test", "Caregiver None", ActorRole.CAREGIVER)

    orgs = OrganizationService(db_session)
    clinic = orgs.create_organization(
        OrganizationCreate(name="Synthetic Clinic Beja", org_type=OrganizationType.CLINIC)
    )
    other_clinic = orgs.create_organization(
        OrganizationCreate(name="Synthetic Clinic Sfax", org_type=OrganizationType.CLINIC)
    )
    pharmacy = orgs.create_organization(
        OrganizationCreate(name="Synthetic Pharmacy", org_type=OrganizationType.PHARMACY)
    )
    for actor, org_id in (
        (doctor, clinic.id),
        (doc_profile, clinic.id),
        (staff, clinic.id),
        (doc_other, other_clinic.id),
        (pharm, pharmacy.id),
    ):
        orgs.add_membership(org_id, OrganizationMembershipCreate(user_id=actor.user_id,
                                                                 role=actor.role))
        actor.org_id = org_id

    orgs.assign_care_team_member(
        patient.user_id,
        CareTeamAssignmentCreate(
            clinician_user_id=doctor.user_id,
            organization_id=clinic.id,
            relationship_role="general_practitioner",
            allowed_categories=[
                DataCategory.PROFILE, DataCategory.CARE_TASKS, DataCategory.APPOINTMENTS
            ],
        ),
    )
    orgs.assign_care_team_member(
        patient.user_id,
        CareTeamAssignmentCreate(
            clinician_user_id=doc_profile.user_id,
            organization_id=clinic.id,
            relationship_role="consultant",
            allowed_categories=[DataCategory.PROFILE],
        ),
    )

    # The clinic (staff + its clinicians) may see profile + appointments only.
    _grant(
        client,
        patient,
        grant_type=GrantType.ORGANIZATION_SHARE,
        actions=["view_appointments"],
        categories=[DataCategory.PROFILE, DataCategory.APPOINTMENTS],
        purpose=AccessPurpose.CARE_COORDINATION,
        grantee_org_id=clinic.id,
    )
    _caregiver_grant(client, patient, cg_view, ["view_care_tasks"], [DataCategory.CARE_TASKS])
    _caregiver_grant(
        client, patient, cg_manage,
        ["view_care_tasks", "manage_care_tasks"], [DataCategory.CARE_TASKS],
    )
    _caregiver_grant(
        client, patient, cg_appt, ["view_appointments"], [DataCategory.APPOINTMENTS]
    )

    return World(
        patient=patient,
        other_patient=other,
        doctor=doctor,
        doctor_profile_only=doc_profile,
        doctor_other_clinic=doc_other,
        clinic_staff=staff,
        pharmacist=pharm,
        caregiver_view=cg_view,
        caregiver_manage=cg_manage,
        caregiver_appointments=cg_appt,
        caregiver_none=cg_none,
        clinic_id=clinic.id,
    )


@pytest.fixture()
def service_bus() -> InProcessEventBus:
    return InProcessEventBus()


@pytest.fixture()
def service(
    db_session: Session,
    patient_core: MockPatientCoreService,
    service_bus: InProcessEventBus,
) -> CoordinationService:
    """Directly constructed service wired to the real PolicyEngine + AuditService."""
    audit = AuditService(db_session)
    policy = PolicyEngine(
        db_session, org_service=OrganizationService(db_session), audit_service=audit
    )
    return CoordinationService(
        db_session,
        patient_core=patient_core,
        policy=policy,
        audit=audit,
        event_bus=service_bus,
    )
