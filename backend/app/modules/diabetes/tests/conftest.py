"""Fixtures for Diabetes module tests — synthetic data only (AGENTS.md rule 5).

Run with: pytest app/modules/diabetes/tests
"""

from collections.abc import Generator
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.router import bind_request_event_session
from app.core.db import Base, get_db
from app.events.bus import InProcessEventBus, get_event_bus
from app.events.schemas import DomainEvent
from app.main import create_app
from app.modules.audit.service import AuditService
from app.modules.diabetes import models as _diabetes_models  # noqa: F401
from app.modules.diabetes.dependencies import get_condition_registry, get_patient_core
from app.modules.diabetes.mocks import MockConditionRegistryService, MockPatientCoreService
from app.modules.diabetes.router import router as diabetes_router
from app.modules.diabetes.service import EVENT_CONDITION_MEASUREMENT_RECORDED, DiabetesService
from app.modules.organizations.schemas import (
    CareTeamAssignmentCreate,
    OrganizationCreate,
    OrganizationMembershipCreate,
)
from app.modules.organizations.service import OrganizationService
from app.security.policy import PolicyEngine
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    ConditionModuleType,
    DataCategory,
    GrantType,
    OrganizationType,
)
from app.shared.schemas import ActorContext
from app.shared.time import utc_now

SCHEMA_MAP = {
    schema: None
    for schema in (
        "iam",
        "audit",
        "patient_core",
        "documents",
        "medication",
        "caregivers",
        "coordination",
        "condition_registry",
        "cancer",
        "diabetes",
        "ai_assistant",
    )
}
PASSWORD = "SyntheticPass123!"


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

    def context(self, request_id: str = "req_diabetes_test") -> ActorContext:
        purpose = {
            ActorRole.PATIENT: AccessPurpose.SELF_MANAGEMENT,
            ActorRole.CAREGIVER: AccessPurpose.CAREGIVER_SUPPORT,
            ActorRole.PHARMACIST: AccessPurpose.DISPENSING,
        }.get(self.role, AccessPurpose.TREATMENT)
        return ActorContext(
            user_id=self.user_id,
            active_role=self.role,
            organization_id=self.org_id,
            purpose=purpose,
            request_id=request_id,
        )


@dataclass
class World:
    """Synthetic diabetes scenario around patient 'Sarah Synthetic'."""

    patient: Actor
    other_patient: Actor
    endo: Actor
    gp_without_diabetes_scope: Actor
    clinic_staff: Actor
    pharmacist: Actor
    caregiver_no_diabetes: Actor
    caregiver_view_only: Actor
    caregiver_glucose: Actor
    clinic_id: UUID
    case_id: UUID
    other_patient_case_id: UUID
    cancer_case_id: UUID
    grant_ids: dict[str, str] = field(default_factory=dict)

    def url(self, resource: str, case_id: UUID | None = None) -> str:
        return f"/api/v1/condition-cases/{case_id or self.case_id}/diabetes/{resource}"


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": SCHEMA_MAP},
    )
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
def registry() -> MockConditionRegistryService:
    return MockConditionRegistryService()


@pytest.fixture()
def patient_core() -> MockPatientCoreService:
    return MockPatientCoreService()


@pytest.fixture()
def client(
    db_session: Session,
    registry: MockConditionRegistryService,
    patient_core: MockPatientCoreService,
) -> Generator[TestClient, None, None]:
    app = create_app()
    app.include_router(
        diabetes_router,
        prefix="/api/v1",
        dependencies=[Depends(bind_request_event_session)],
    )
    get_event_bus().clear()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_condition_registry] = lambda: registry
    app.dependency_overrides[get_patient_core] = lambda: patient_core

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    get_event_bus().clear()


@pytest.fixture()
def captured_events() -> list[DomainEvent]:
    events: list[DomainEvent] = []
    get_event_bus().subscribe(
        EVENT_CONDITION_MEASUREMENT_RECORDED,
        "diabetes.test.capture",
        events.append,
    )
    return events


def _register(client: TestClient, email: str, display_name: str, role: ActorRole) -> Actor:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": display_name},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    return Actor(
        user_id=UUID(body["user"]["id"]),
        token=body["access_token"],
        role=role,
    )


def _grant_caregiver(
    client: TestClient,
    patient: Actor,
    caregiver: Actor,
    *,
    actions: list[str],
    categories: list[DataCategory],
) -> str:
    res = client.post(
        f"/api/v1/patients/{patient.user_id}/access-grants",
        headers=patient.headers,
        json={
            "grantee_user_id": str(caregiver.user_id),
            "grant_type": GrantType.CAREGIVER_DELEGATION.value,
            "data_categories": [c.value for c in categories],
            "permitted_actions": actions,
            "purpose": AccessPurpose.CAREGIVER_SUPPORT.value,
            "valid_until": (utc_now() + timedelta(days=30)).isoformat(),
        },
    )
    assert res.status_code == 201, res.text
    return str(res.json()["id"])


@pytest.fixture()
def world(
    client: TestClient,
    db_session: Session,
    registry: MockConditionRegistryService,
) -> World:
    patient = _register(client, "sarah.diabetes@example.test", "Sarah Synthetic", ActorRole.PATIENT)
    other = _register(client, "other.diabetes@example.test", "Other Synthetic", ActorRole.PATIENT)
    endo = _register(
        client, "endo.synthetic@example.test", "Dr Endo Synthetic", ActorRole.CLINICIAN
    )
    gp = _register(client, "gp.nodia@example.test", "Dr GP Synthetic", ActorRole.CLINICIAN)
    staff = _register(client, "staff.dia@example.test", "Staff Synthetic", ActorRole.CLINIC_STAFF)
    pharm = _register(client, "pharm.dia@example.test", "Pharm Synthetic", ActorRole.PHARMACIST)
    cg_none = _register(client, "cg.nodia@example.test", "Caregiver None", ActorRole.CAREGIVER)
    cg_view = _register(client, "cg.viewdia@example.test", "Caregiver View", ActorRole.CAREGIVER)
    cg_glu = _register(client, "cg.gludia@example.test", "Caregiver Glucose", ActorRole.CAREGIVER)

    orgs = OrganizationService(db_session)
    clinic = orgs.create_organization(
        OrganizationCreate(
            name="Synthetic Diabetes Clinic",
            org_type=OrganizationType.CLINIC,
            city="Tunis",
        )
    )
    pharmacy = orgs.create_organization(
        OrganizationCreate(
            name="Synthetic Pharmacy",
            org_type=OrganizationType.PHARMACY,
            city="Tunis",
        )
    )
    for actor, org_id in ((endo, clinic.id), (gp, clinic.id), (staff, clinic.id)):
        orgs.add_membership(
            org_id,
            OrganizationMembershipCreate(user_id=actor.user_id, role=actor.role),
        )
        actor.org_id = org_id
    orgs.add_membership(
        pharmacy.id,
        OrganizationMembershipCreate(user_id=pharm.user_id, role=pharm.role),
    )
    pharm.org_id = pharmacy.id

    orgs.assign_care_team_member(
        patient.user_id,
        CareTeamAssignmentCreate(
            clinician_user_id=endo.user_id,
            organization_id=clinic.id,
            relationship_role="primary_endocrinologist",
            allowed_categories=[DataCategory.PROFILE, DataCategory.DIABETES],
        ),
    )
    orgs.assign_care_team_member(
        patient.user_id,
        CareTeamAssignmentCreate(
            clinician_user_id=gp.user_id,
            organization_id=clinic.id,
            relationship_role="general_practitioner",
            allowed_categories=[DataCategory.PROFILE, DataCategory.MEDICATIONS],
        ),
    )

    grants = {
        "no_diabetes": _grant_caregiver(
            client,
            patient,
            cg_none,
            actions=["view_appointments", "view_diabetes", "record_glucose"],
            categories=[DataCategory.APPOINTMENTS],
        ),
        "view_only": _grant_caregiver(
            client,
            patient,
            cg_view,
            actions=["view_diabetes"],
            categories=[DataCategory.DIABETES],
        ),
        "glucose": _grant_caregiver(
            client,
            patient,
            cg_glu,
            actions=["view_diabetes", "record_glucose", "record_symptom"],
            categories=[DataCategory.DIABETES],
        ),
    }

    case = registry.register_case(
        patient_id=patient.user_id,
        module_type=ConditionModuleType.DIABETES,
        lead_clinician_id=endo.user_id,
        lead_org_id=clinic.id,
    )
    other_case = registry.register_case(
        patient_id=other.user_id,
        module_type=ConditionModuleType.DIABETES,
    )
    cancer_case = registry.register_case(
        patient_id=patient.user_id,
        module_type=ConditionModuleType.CANCER,
    )

    return World(
        patient=patient,
        other_patient=other,
        endo=endo,
        gp_without_diabetes_scope=gp,
        clinic_staff=staff,
        pharmacist=pharm,
        caregiver_no_diabetes=cg_none,
        caregiver_view_only=cg_view,
        caregiver_glucose=cg_glu,
        clinic_id=clinic.id,
        case_id=case.id,
        other_patient_case_id=other_case.id,
        cancer_case_id=cancer_case.id,
        grant_ids=grants,
    )


@pytest.fixture()
def service_bus() -> InProcessEventBus:
    return InProcessEventBus()


@pytest.fixture()
def service(
    db_session: Session,
    registry: MockConditionRegistryService,
    patient_core: MockPatientCoreService,
    service_bus: InProcessEventBus,
) -> DiabetesService:
    audit = AuditService(db_session)
    policy = PolicyEngine(
        db_session,
        org_service=OrganizationService(db_session),
        audit_service=audit,
    )
    return DiabetesService(
        db_session,
        registry=registry,
        patient_core=patient_core,
        policy=policy,
        audit=audit,
        event_bus=service_bus,
    )
