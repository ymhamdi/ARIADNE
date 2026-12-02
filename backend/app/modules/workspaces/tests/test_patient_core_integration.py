"""Phase 4 integration: coordination + workspaces against Member 2's REAL `patient_core`.

Only medication, condition registry and the care-team directory are still MOCK_ADAPTERs.
Patients are created through `PatientCoreService`, so `patient_id != user_id` here — this proves
the PolicyEngine owner lookup, reminders and the doctor brief all use the real identity mapping.
Member 2's own event handlers are registered, so `CareTaskCreated` is projected onto their
timeline and comes back through the brief.
"""

from collections.abc import Generator
from datetime import date, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.db import get_db
from app.events.bus import InProcessEventBus, get_event_bus
from app.main import create_app
from app.modules.audit.service import AuditService
from app.modules.coordination.adapters import PatientCoreAdapter
from app.modules.coordination.router import router as coordination_router
from app.modules.coordination.service import CoordinationService
from app.modules.organizations.schemas import (
    CareTeamAssignmentCreate,
    OrganizationCreate,
    OrganizationMembershipCreate,
)
from app.modules.organizations.service import OrganizationService
from app.modules.patient_core.events import register_patient_core_event_handlers
from app.modules.patient_core.schemas import AllergyCreate, PatientCreateRequest
from app.modules.patient_core.service import PatientCoreService
from app.modules.workspaces.dependencies import (
    get_care_team_directory,
    get_condition_registry,
    get_medication,
)
from app.modules.workspaces.router import router as workspaces_router
from app.modules.workspaces.tests.conftest import PASSWORD, Actor, Mocks
from app.security.policy import PolicyEngine
from app.shared.enums import ActorRole, DataCategory, OrganizationType
from app.shared.time import utc_now


@pytest.fixture()
def live_client(db_session: Session, mocks: Mocks) -> Generator[TestClient, None, None]:
    app = create_app()
    app.include_router(coordination_router, prefix="/api/v1")
    app.include_router(workspaces_router, prefix="/api/v1")
    bus = get_event_bus()
    bus.clear()
    # Member 2's subscribers, writing through a session on the same in-memory test database.
    register_patient_core_event_handlers(
        bus, session_factory=sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    )

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    # Still mocked: medication (Member 2), condition registry + care-team directory (Member 1).
    app.dependency_overrides[get_medication] = lambda: mocks.medication
    app.dependency_overrides[get_condition_registry] = lambda: mocks.conditions
    app.dependency_overrides[get_care_team_directory] = lambda: mocks.care_team
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    bus.clear()


def _register(client: TestClient, email: str, name: str, role: ActorRole) -> Actor:
    res = client.post("/api/v1/auth/register",
                      json={"email": email, "password": PASSWORD, "display_name": name})
    assert res.status_code == 201, res.text
    body = res.json()
    return Actor(user_id=UUID(body["user"]["id"]), token=body["access_token"], role=role)


def _patient_core(db: Session) -> PatientCoreService:
    return PatientCoreService(db, audit_service=AuditService(db), event_bus=get_event_bus(),
                              org_service=OrganizationService(db))


@pytest.fixture()
def scenario(live_client: TestClient, db_session: Session) -> dict[str, object]:
    salma = _register(live_client, "salma.real@example.test", "Salma Synthetic", ActorRole.PATIENT)
    other = _register(live_client, "other.real@example.test", "Other Synthetic", ActorRole.PATIENT)
    doctor = _register(live_client, "dr.real@example.test", "Dr Real Synthetic",
                       ActorRole.CLINICIAN)

    orgs = OrganizationService(db_session)
    clinic = orgs.create_organization(
        OrganizationCreate(name="Synthetic Clinic Kef", org_type=OrganizationType.CLINIC))
    orgs.add_membership(clinic.id, OrganizationMembershipCreate(user_id=doctor.user_id,
                                                                role=ActorRole.CLINICIAN))
    doctor.org_id = clinic.id

    core = _patient_core(db_session)
    created = core.create_patient(
        PatientCreateRequest(first_name="Salma", last_name="Synthetic",
                             date_of_birth=date(1968, 4, 2), sex_at_birth="female"),
        actor=salma.context(),
    )
    patient_id = created.patient.id
    assert patient_id != salma.user_id  # real identity mapping, not the Phase 2 shortcut
    core.create_allergy(patient_id, AllergyCreate(substance="Penicillin (synthetic)",
                                                  severity="severe"), actor=salma.context())

    orgs.assign_care_team_member(patient_id, CareTeamAssignmentCreate(
        clinician_user_id=doctor.user_id, organization_id=clinic.id,
        relationship_role="general_practitioner",
        allowed_categories=[DataCategory.PROFILE, DataCategory.ALLERGIES,
                            DataCategory.CARE_TASKS, DataCategory.APPOINTMENTS]))
    return {"salma": salma, "other": other, "doctor": doctor, "patient_id": patient_id}


def test_care_task_reaches_patient_timeline_and_doctor_brief(
    live_client: TestClient, scenario: dict[str, object]
) -> None:
    doctor, salma = scenario["doctor"], scenario["salma"]
    assert isinstance(doctor, Actor) and isinstance(salma, Actor)
    pid = scenario["patient_id"]

    created = live_client.post(
        f"/api/v1/patients/{pid}/care-tasks",
        headers=doctor.headers,
        json={"title": "Synthetic HbA1c check", "task_type": "lab_test",
              "due_at": (utc_now() + timedelta(days=30)).isoformat()},
    )
    assert created.status_code == 201, created.text

    brief = live_client.get(f"/api/v1/workspaces/doctor/patients/{pid}/brief",
                            headers=doctor.headers)
    assert brief.status_code == 200, brief.text
    body = brief.json()
    assert body["profile"]["display_name"] == "Salma Synthetic"
    assert body["profile"]["sex"] == "female"
    assert body["allergies"] == [{
        "substance": "Penicillin (synthetic)", "reaction": None, "severity": "severe",
        "verification_status": "self_reported",  # provenance from Member 2's record
    }]
    titles = [(i["category"], i["title"]) for i in body["recent_timeline"]]
    assert ("care_tasks", "Follow-up care task created") in titles  # Member 2's projection
    assert [t["title"] for t in body["open_care_tasks"]] == ["Synthetic HbA1c check"]
    # Real sources are no longer labelled as demo data; medications are out of this doctor's
    # scope, so that (still mocked) section is withheld rather than served.
    assert body["mock_sections"] == ["condition_cases"]
    assert body["withheld_sections"] == ["active_medications"]


def test_patient_reaches_own_tasks_through_real_owner_lookup(
    live_client: TestClient, scenario: dict[str, object]
) -> None:
    doctor, salma, other = scenario["doctor"], scenario["salma"], scenario["other"]
    assert isinstance(doctor, Actor) and isinstance(salma, Actor) and isinstance(other, Actor)
    pid = scenario["patient_id"]
    live_client.post(f"/api/v1/patients/{pid}/care-tasks", headers=doctor.headers,
                     json={"title": "Synthetic eye exam"})

    own = live_client.get(f"/api/v1/patients/{pid}/care-tasks", headers=salma.headers)
    assert own.status_code == 200, own.text
    assert own.json()["total"] == 1
    task_id = own.json()["items"][0]["id"]
    done = live_client.patch(f"/api/v1/care-tasks/{task_id}", headers=salma.headers,
                             json={"status": "completed"})
    assert done.status_code == 200, done.text

    stranger = live_client.get(f"/api/v1/patients/{pid}/care-tasks", headers=other.headers)
    assert stranger.status_code == 403
    assert stranger.json()["error"]["code"] == "ACCESS_DENIED_RELATIONSHIP"


def test_reminders_follow_the_real_owner_and_skip_unclaimed_patients(
    live_client: TestClient, scenario: dict[str, object], db_session: Session
) -> None:
    doctor, salma = scenario["doctor"], scenario["salma"]
    assert isinstance(doctor, Actor) and isinstance(salma, Actor)
    core = _patient_core(db_session)
    audit = AuditService(db_session)
    coordination = CoordinationService(
        db_session,
        patient_core=PatientCoreAdapter(core),
        policy=PolicyEngine(db_session, org_service=OrganizationService(db_session),
                            audit_service=audit,
                            patient_owner_resolver=core.get_patient_owner_user_id),
        audit=audit,
        event_bus=InProcessEventBus(),
    )
    due = (utc_now() + timedelta(days=10)).isoformat()

    res = live_client.post(f"/api/v1/patients/{scenario['patient_id']}/care-tasks",
                           headers=doctor.headers, json={"title": "Synthetic visit", "due_at": due})
    assert res.status_code == 201, res.text
    assert len(coordination.list_queued_notifications(salma.user_id)) == 1

    # A clinic-registered provisional patient has no login yet: no reminder can be addressed.
    provisional = core.create_patient(
        PatientCreateRequest(first_name="Leila", last_name="Synthetic"), actor=doctor.context()
    )
    assert provisional.patient.profile_status == "provisional"
    assert doctor.org_id is not None
    OrganizationService(db_session).assign_care_team_member(
        provisional.patient.id,
        CareTeamAssignmentCreate(clinician_user_id=doctor.user_id, organization_id=doctor.org_id,
                                 relationship_role="general_practitioner",
                                 allowed_categories=[DataCategory.CARE_TASKS]),
    )
    res = live_client.post(f"/api/v1/patients/{provisional.patient.id}/care-tasks",
                           headers=doctor.headers, json={"title": "Synthetic visit", "due_at": due})
    assert res.status_code == 201, res.text
    assert coordination.list_queued_notifications(doctor.user_id) == []
