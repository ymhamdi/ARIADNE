"""Fixtures for Workspaces BFF tests — synthetic data only (AGENTS.md rule 5).

Run with:  pytest app/modules/workspaces/tests

Identity note: until Member 2 merges `patient_core`, patient_id == user_id (Phase 2 resolver).
"""

from collections.abc import Generator
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import Base, get_db
from app.events.bus import InProcessEventBus, get_event_bus
from app.main import create_app
from app.modules.audit.service import AuditService
from app.modules.coordination.dependencies import get_patient_core
from app.modules.coordination.mocks import MockPatientCoreService
from app.modules.coordination.service import CoordinationService
from app.modules.organizations.schemas import (
    CareTeamAssignmentCreate,
    OrganizationCreate,
    OrganizationMembershipCreate,
)
from app.modules.organizations.service import OrganizationService
from app.modules.workspaces.dependencies import (
    get_care_team_directory,
    get_condition_registry,
    get_medication,
    get_patient_directory,
)
from app.modules.workspaces.mocks import (
    MockCareTeamDirectory,
    MockConditionRegistry,
    MockMedicationService,
    MockPatientDirectory,
)
from app.modules.workspaces.ports import (
    AllergyRef,
    CareTeamLinkRef,
    ConditionCaseRef,
    DispenseRecordRef,
    MedicationRef,
    PatientProfileRef,
    TimelineItemRef,
)
from app.modules.workspaces.router import router as workspaces_router
from app.security.policy import PolicyEngine
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    ConditionCaseStatus,
    ConditionModuleType,
    DataCategory,
    GrantType,
    OrganizationType,
    VerificationStatus,
)
from app.shared.ids import new_uuid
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

    def context(self) -> ActorContext:
        purpose = {
            ActorRole.PATIENT: AccessPurpose.SELF_MANAGEMENT,
            ActorRole.PHARMACIST: AccessPurpose.DISPENSING,
        }.get(self.role, AccessPurpose.TREATMENT)
        return ActorContext(user_id=self.user_id, active_role=self.role,
                            organization_id=self.org_id, purpose=purpose, request_id="req_test")


@dataclass
class Mocks:
    directory: MockPatientDirectory
    medication: MockMedicationService
    conditions: MockConditionRegistry
    care_team: MockCareTeamDirectory
    patient_core: MockPatientCoreService


@dataclass
class World:
    patient: Actor
    other_patient: Actor
    gp: Actor  # broad care-team scope incl. diabetes, no cancer
    oncologist: Actor  # profile + cancer only
    unassigned: Actor  # same clinic, no relationship
    shared_doctor: Actor  # clinician_share grant from the patient
    clinic_staff: Actor
    pharmacist: Actor
    pharmacist_at_clinic: Actor  # pharmacist role, but the org is a clinic
    clinic_id: UUID
    pharmacy_id: UUID
    other_pharmacy_id: UUID
    cancer_case_id: UUID
    diabetes_case_id: UUID
    share_grant_id: str

    @property
    def pid(self) -> UUID:
        return self.patient.user_id

    def brief_url(self, patient_id: UUID | None = None) -> str:
        return f"/api/v1/workspaces/doctor/patients/{patient_id or self.pid}/brief"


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
def mocks() -> Mocks:
    return Mocks(
        directory=MockPatientDirectory(),
        medication=MockMedicationService(),
        conditions=MockConditionRegistry(),
        care_team=MockCareTeamDirectory(),
        patient_core=MockPatientCoreService(),
    )


@pytest.fixture()
def client(db_session: Session, mocks: Mocks) -> Generator[TestClient, None, None]:
    app = create_app()
    # Test-only mount; production registration is Member 1's one-line PR in api/v1/router.py.
    app.include_router(workspaces_router, prefix="/api/v1")
    get_event_bus().clear()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_patient_directory] = lambda: mocks.directory
    app.dependency_overrides[get_medication] = lambda: mocks.medication
    app.dependency_overrides[get_condition_registry] = lambda: mocks.conditions
    app.dependency_overrides[get_care_team_directory] = lambda: mocks.care_team
    app.dependency_overrides[get_patient_core] = lambda: mocks.patient_core
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_event_bus().clear()


@pytest.fixture()
def coordination(db_session: Session, mocks: Mocks) -> CoordinationService:
    audit = AuditService(db_session)
    policy = PolicyEngine(db_session, org_service=OrganizationService(db_session),
                          audit_service=audit)
    return CoordinationService(db_session, patient_core=mocks.patient_core, policy=policy,
                               audit=audit, event_bus=InProcessEventBus())


def _register(client: TestClient, email: str, name: str, role: ActorRole) -> Actor:
    res = client.post("/api/v1/auth/register",
                      json={"email": email, "password": PASSWORD, "display_name": name})
    assert res.status_code == 201, res.text
    body = res.json()
    return Actor(user_id=UUID(body["user"]["id"]), token=body["access_token"], role=role)


def _seed_patient_records(mocks: Mocks, patient_id: UUID, name: str) -> None:
    now = utc_now()
    mocks.directory.profiles[patient_id] = PatientProfileRef(
        patient_id=patient_id, display_name=name, date_of_birth=date(1968, 4, 2), city="Beja"
    )
    mocks.directory.allergies[patient_id] = [
        AllergyRef(substance="Penicillin (synthetic)", severity="severe",
                   verification_status=VerificationStatus.CLINICIAN_VERIFIED),
    ]
    mocks.directory.timeline[patient_id] = [
        TimelineItemRef(occurred_at=now - timedelta(days=3), category=DataCategory.ENCOUNTERS,
                        title="Synthetic GP consultation",
                        verification_status=VerificationStatus.CLINICIAN_VERIFIED),
        TimelineItemRef(occurred_at=now - timedelta(days=2), category=DataCategory.CANCER,
                        title="Synthetic chemotherapy session",
                        verification_status=VerificationStatus.CLINICIAN_VERIFIED),
        TimelineItemRef(occurred_at=now - timedelta(days=1), category=DataCategory.DIABETES,
                        title="Synthetic glucose reading",
                        verification_status=VerificationStatus.SELF_REPORTED),
    ]
    mocks.medication.active[patient_id] = [
        MedicationRef(medication_id=new_uuid(), name="Metformin (synthetic)",
                      dose_text="850 mg twice daily",
                      verification_status=VerificationStatus.PATIENT_CONFIRMED),
    ]


@pytest.fixture()
def world(client: TestClient, db_session: Session, mocks: Mocks) -> World:
    reg = _register
    patient = reg(client, "salma@example.test", "Salma Synthetic", ActorRole.PATIENT)
    other = reg(client, "hedi@example.test", "Hedi Synthetic", ActorRole.PATIENT)
    gp = reg(client, "gp@example.test", "Dr GP Synthetic", ActorRole.CLINICIAN)
    onco = reg(client, "onco@example.test", "Dr Onco Synthetic", ActorRole.CLINICIAN)
    unassigned = reg(client, "free@example.test", "Dr Free Synthetic", ActorRole.CLINICIAN)
    shared = reg(client, "shared@example.test", "Dr Shared Synthetic", ActorRole.CLINICIAN)
    staff = reg(client, "staff@example.test", "Staff Synthetic", ActorRole.CLINIC_STAFF)
    pharm = reg(client, "pharm@example.test", "Pharm Synthetic", ActorRole.PHARMACIST)
    pharm_clinic = reg(client, "pharm2@example.test", "Pharm Clinic", ActorRole.PHARMACIST)

    orgs = OrganizationService(db_session)
    clinic = orgs.create_organization(
        OrganizationCreate(name="Synthetic Clinic Beja", org_type=OrganizationType.CLINIC))
    pharmacy = orgs.create_organization(
        OrganizationCreate(name="Synthetic Pharmacy", org_type=OrganizationType.PHARMACY))
    other_pharmacy = orgs.create_organization(
        OrganizationCreate(name="Other Pharmacy", org_type=OrganizationType.PHARMACY))
    for actor, org in ((gp, clinic.id), (onco, clinic.id), (unassigned, clinic.id),
                       (shared, clinic.id), (staff, clinic.id), (pharm, pharmacy.id),
                       (pharm_clinic, clinic.id)):
        orgs.add_membership(org, OrganizationMembershipCreate(user_id=actor.user_id,
                                                              role=actor.role))
        actor.org_id = org

    gp_scope = [DataCategory.PROFILE, DataCategory.ALLERGIES, DataCategory.MEDICATIONS,
                DataCategory.ENCOUNTERS, DataCategory.CARE_TASKS, DataCategory.APPOINTMENTS,
                DataCategory.DIABETES]
    for pid in (patient.user_id, other.user_id):
        orgs.assign_care_team_member(pid, CareTeamAssignmentCreate(
            clinician_user_id=gp.user_id, organization_id=clinic.id,
            relationship_role="general_practitioner", allowed_categories=gp_scope))
    orgs.assign_care_team_member(patient.user_id, CareTeamAssignmentCreate(
        clinician_user_id=onco.user_id, organization_id=clinic.id,
        relationship_role="oncologist",
        allowed_categories=[DataCategory.PROFILE, DataCategory.CANCER]))

    share = client.post(
        f"/api/v1/patients/{patient.user_id}/access-grants",
        headers=patient.headers,
        json={
            "grantee_user_id": str(shared.user_id),
            "grant_type": GrantType.CLINICIAN_SHARE.value,
            "permitted_actions": ["read"],
            "data_categories": ["profile", "medications"],
            "purpose": AccessPurpose.TREATMENT.value,
            "valid_until": (utc_now() + timedelta(days=7)).isoformat(),
        },
    )
    assert share.status_code == 201, share.text

    _seed_patient_records(mocks, patient.user_id, "Salma Synthetic")
    _seed_patient_records(mocks, other.user_id, "Hedi Synthetic")
    cancer = ConditionCaseRef(id=new_uuid(), patient_id=patient.user_id,
                              module_type=ConditionModuleType.CANCER,
                              status=ConditionCaseStatus.ACTIVE, lead_clinician_id=onco.user_id)
    diabetes = ConditionCaseRef(id=new_uuid(), patient_id=patient.user_id,
                                module_type=ConditionModuleType.DIABETES,
                                status=ConditionCaseStatus.ACTIVE)
    closed = ConditionCaseRef(id=new_uuid(), patient_id=patient.user_id,
                              module_type=ConditionModuleType.DIABETES,
                              status=ConditionCaseStatus.CLOSED)
    mocks.conditions.cases[patient.user_id] = [cancer, diabetes, closed]

    since = utc_now() - timedelta(days=30)
    mocks.care_team.links[(gp.user_id, clinic.id)] = [
        CareTeamLinkRef(patient_id=other.user_id, relationship_role="general_practitioner",
                        since=since),
        CareTeamLinkRef(patient_id=patient.user_id, relationship_role="general_practitioner",
                        since=since),
        # Stale directory entry: no live relationship -> must be dropped by the BFF.
        CareTeamLinkRef(patient_id=new_uuid(), relationship_role="former_patient", since=since),
    ]
    mocks.care_team.links[(onco.user_id, clinic.id)] = [
        CareTeamLinkRef(patient_id=patient.user_id, relationship_role="oncologist", since=since),
    ]

    def dispense(org: UUID, hours_ago: int, drug: str) -> DispenseRecordRef:
        return DispenseRecordRef(
            dispense_id=new_uuid(), prescription_id=new_uuid(),
            dispensed_at=utc_now() - timedelta(hours=hours_ago), drug_name=drug,
            dose_text="1 tablet twice daily", quantity_dispensed=30, remaining_quantity=60,
            dispense_type="partial", dispensed_by_user_id=pharm.user_id,
            patient_reference="S. S.",
        )

    mocks.medication.dispenses[pharmacy.id] = [
        dispense(pharmacy.id, 5, "Metformin (synthetic)"),
        dispense(pharmacy.id, 1, "Amlodipine (synthetic)"),
        dispense(pharmacy.id, 3, "Atorvastatin (synthetic)"),
    ]
    mocks.medication.dispenses[other_pharmacy.id] = [
        dispense(other_pharmacy.id, 2, "Other pharmacy drug (synthetic)"),
    ]

    return World(
        patient=patient, other_patient=other, gp=gp, oncologist=onco, unassigned=unassigned,
        shared_doctor=shared, clinic_staff=staff, pharmacist=pharm,
        pharmacist_at_clinic=pharm_clinic, clinic_id=clinic.id, pharmacy_id=pharmacy.id,
        other_pharmacy_id=other_pharmacy.id, cancer_case_id=cancer.id,
        diabetes_case_id=diabetes.id, share_grant_id=str(share.json()["id"]),
    )
