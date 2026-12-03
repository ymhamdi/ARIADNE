"""Fixtures for Cancer module tests — synthetic data only (AGENTS.md rule 5).

Run with:  pytest app/modules/cancer/tests
(`[tool.pytest.ini_options].testpaths` only lists `tests/`, owned by Member 1.)

Boundary note: these fixtures never import another module's `.models`. Users are registered via
HTTP, organizations/care teams via `OrganizationService`, grants via the consent HTTP API.
Importing `app.main` registers the iam/audit/organizations ORM metadata transitively.

Patient identity note: until Member 2 merges `patient_core`, the PolicyEngine's Phase 2 owner
resolver treats `patient_id == user_id`, so synthetic patients use their user id as patient id.
"""

from collections.abc import Generator
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.db import Base, create_sqlite_test_engine, get_db
from app.events.bus import InProcessEventBus, get_event_bus
from app.events.schemas import DomainEvent
from app.main import create_app
from app.modules.audit.service import AuditService
from app.modules.cancer import models as _cancer_models  # noqa: F401  (registers cancer tables)
from app.modules.cancer.dependencies import get_condition_registry, get_patient_core
from app.modules.cancer.mocks import MockConditionRegistryService, MockPatientCoreService
from app.modules.cancer.router import router as cancer_router
from app.modules.cancer.service import EVENT_CONDITION_MEASUREMENT_RECORDED, CancerService
from app.modules.organizations.schemas import (
    CareTeamAssignmentCreate,
    OrganizationCreate,
    OrganizationMembershipCreate,
)
from app.modules.organizations.service import OrganizationService
from app.modules.patient_core.events import register_patient_core_event_handlers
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
        "iam", "audit", "patient_core", "documents", "medication", "caregivers",
        "coordination", "condition_registry", "cancer", "diabetes", "ai_assistant",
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

    def context(self, request_id: str = "req_test") -> ActorContext:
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
    """Synthetic oncology scenario around patient 'Sarah Synthetic'."""

    patient: Actor
    other_patient: Actor
    oncologist: Actor
    gp_without_cancer_scope: Actor
    clinic_staff: Actor
    pharmacist: Actor
    caregiver_no_cancer: Actor
    caregiver_view_only: Actor
    caregiver_symptoms: Actor
    clinic_id: UUID
    case_id: UUID
    other_patient_case_id: UUID
    diabetes_case_id: UUID
    grant_ids: dict[str, str] = field(default_factory=dict)

    def url(self, resource: str, case_id: UUID | None = None) -> str:
        return f"/api/v1/condition-cases/{case_id or self.case_id}/cancer/{resource}"


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_sqlite_test_engine()
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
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
    # Test-only mount; production registration is Member 1's one-line PR in api/v1/router.py.
    app.include_router(cancer_router, prefix="/api/v1")
    get_event_bus().clear()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_condition_registry] = lambda: registry
    app.dependency_overrides[get_patient_core] = lambda: patient_core
    with TestClient(app) as test_client:
        get_event_bus().clear()
        register_patient_core_event_handlers(
            get_event_bus(),
            session_factory=sessionmaker(
                bind=db_session.get_bind(),
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
            ),
        )
        yield test_client
    app.dependency_overrides.clear()
    get_event_bus().clear()


@pytest.fixture()
def captured_events(client: TestClient) -> list[DomainEvent]:
    """Collect every `ConditionMeasurementRecorded` published during a test."""
    events: list[DomainEvent] = []
    get_event_bus().subscribe(
        EVENT_CONDITION_MEASUREMENT_RECORDED, "cancer_test_capture", events.append
    )
    return events


def _register(client: TestClient, email: str, name: str, role: ActorRole) -> Actor:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": name},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    return Actor(user_id=UUID(body["user"]["id"]), token=body["access_token"], role=role)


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
            "permitted_actions": actions,
            "data_categories": [c.value for c in categories],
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
    reg = _register
    patient = reg(client, "sarah.synthetic@example.test", "Sarah Synthetic", ActorRole.PATIENT)
    other = reg(client, "other.synthetic@example.test", "Other Synthetic", ActorRole.PATIENT)
    onco = reg(client, "onco.synthetic@example.test", "Dr Onco Synthetic", ActorRole.CLINICIAN)
    gp = reg(client, "gp.synthetic@example.test", "Dr GP Synthetic", ActorRole.CLINICIAN)
    staff = reg(client, "staff.synthetic@example.test", "Staff Synthetic", ActorRole.CLINIC_STAFF)
    pharm = reg(client, "pharm.synthetic@example.test", "Pharm Synthetic", ActorRole.PHARMACIST)
    cg_none = reg(client, "cg.none@example.test", "Caregiver None", ActorRole.CAREGIVER)
    cg_view = reg(client, "cg.view@example.test", "Caregiver View", ActorRole.CAREGIVER)
    cg_sym = reg(client, "cg.sym@example.test", "Caregiver Symptoms", ActorRole.CAREGIVER)

    orgs = OrganizationService(db_session)
    clinic = orgs.create_organization(
        OrganizationCreate(
            name="Synthetic Oncology Clinic", org_type=OrganizationType.CLINIC, city="Tunis"
        )
    )
    pharmacy = orgs.create_organization(
        OrganizationCreate(
            name="Synthetic Pharmacy", org_type=OrganizationType.PHARMACY, city="Tunis"
        )
    )
    for actor, org_id in ((onco, clinic.id), (gp, clinic.id), (staff, clinic.id)):
        orgs.add_membership(org_id, OrganizationMembershipCreate(user_id=actor.user_id,
                                                                 role=actor.role))
        actor.org_id = org_id
    orgs.add_membership(
        pharmacy.id, OrganizationMembershipCreate(user_id=pharm.user_id, role=pharm.role)
    )
    pharm.org_id = pharmacy.id

    orgs.assign_care_team_member(
        patient.user_id,
        CareTeamAssignmentCreate(
            clinician_user_id=onco.user_id,
            organization_id=clinic.id,
            relationship_role="primary_oncologist",
            allowed_categories=[DataCategory.PROFILE, DataCategory.CANCER],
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
        # Holds every cancer *action* but not the `cancer` *category*, so denials prove the
        # DataCategory.CANCER scope check (not just an action mismatch).
        "no_cancer": _grant_caregiver(
            client, patient, cg_none,
            actions=["view_appointments", "view_cancer", "record_symptom"],
            categories=[DataCategory.APPOINTMENTS],
        ),
        "view_only": _grant_caregiver(
            client, patient, cg_view,
            actions=["view_cancer"], categories=[DataCategory.CANCER],
        ),
        "symptoms": _grant_caregiver(
            client, patient, cg_sym,
            actions=["view_cancer", "record_symptom"], categories=[DataCategory.CANCER],
        ),
    }

    case = registry.register_case(
        patient_id=patient.user_id, lead_clinician_id=onco.user_id, lead_org_id=clinic.id
    )
    other_case = registry.register_case(patient_id=other.user_id)
    diabetes_case = registry.register_case(
        patient_id=patient.user_id, module_type=ConditionModuleType.DIABETES
    )

    return World(
        patient=patient,
        other_patient=other,
        oncologist=onco,
        gp_without_cancer_scope=gp,
        clinic_staff=staff,
        pharmacist=pharm,
        caregiver_no_cancer=cg_none,
        caregiver_view_only=cg_view,
        caregiver_symptoms=cg_sym,
        clinic_id=clinic.id,
        case_id=case.id,
        other_patient_case_id=other_case.id,
        diabetes_case_id=diabetes_case.id,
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
) -> CancerService:
    """Directly constructed service (no HTTP) wired to the real PolicyEngine + AuditService."""
    audit = AuditService(db_session)
    policy = PolicyEngine(db_session, org_service=OrganizationService(db_session),
                          audit_service=audit)
    return CancerService(
        db_session,
        registry=registry,
        patient_core=patient_core,
        policy=policy,
        audit=audit,
        event_bus=service_bus,
    )
