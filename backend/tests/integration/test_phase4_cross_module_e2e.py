"""End-to-end Phase 4 cross-module test across M1 (IAM/Orgs/Audit), M2 (PatientCore),
M4 (Coordination/Workspaces), and M6 (AI Assistant) through the unified FastAPI app.
"""

from datetime import timedelta
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.organizations.schemas import CareTeamAssignmentCreate, OrganizationMembershipCreate
from app.modules.organizations.service import OrganizationService
from app.shared.enums import ActorRole, DataCategory
from app.shared.time import utc_now
from tests.helpers import auth_headers


def test_unified_app_cross_module_workflow(
    client: TestClient,
    db_session: Session,
    seed_admin_and_org,
) -> None:
    _, clinic_id = seed_admin_and_org()

    pat_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "sarah.e2e@example.test",
            "password": "StrongPass123!",
            "display_name": "Sarah E2E",
        },
    ).json()
    doc_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dr.amira.e2e@example.test",
            "password": "StrongPass123!",
            "display_name": "Dr. Amira",
        },
    ).json()
    pharm_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "pharm.karim.e2e@example.test",
            "password": "StrongPass123!",
            "display_name": "Pharm Karim",
        },
    ).json()

    org_service = OrganizationService(db_session)
    org_service.add_membership(
        clinic_id,
        OrganizationMembershipCreate(user_id=UUID(doc_reg["user"]["id"]), role=ActorRole.CLINICIAN),
    )
    org_service.add_membership(
        clinic_id,
        OrganizationMembershipCreate(
            user_id=UUID(pharm_reg["user"]["id"]),
            role=ActorRole.PHARMACIST,
        ),
    )

    pat_headers = auth_headers(pat_reg["access_token"], role=ActorRole.PATIENT)
    doc_headers = auth_headers(doc_reg["access_token"], role=ActorRole.CLINICIAN, org_id=clinic_id)
    pharm_headers = auth_headers(
        pharm_reg["access_token"],
        role=ActorRole.PHARMACIST,
        org_id=clinic_id,
    )

    # 1. Patient creates real longitudinal record (patient_id != user_id) + allergy
    created_pat = client.post(
        "/api/v1/patients",
        headers=pat_headers,
        json={"first_name": "Sarah", "last_name": "Benali", "preferred_language": "en"},
    )
    assert created_pat.status_code == 201, created_pat.text
    patient_id = UUID(created_pat.json()["patient"]["id"])
    assert str(patient_id) != pat_reg["user"]["id"]

    allergy = client.post(
        f"/api/v1/patients/{patient_id}/allergies",
        headers=pat_headers,
        json={"substance": "Penicillin", "reaction": "Rash", "severity": "severe"},
    )
    assert allergy.status_code == 201

    # 2. Assign doctor to care team
    org_service.assign_care_team_member(
        patient_id,
        CareTeamAssignmentCreate(
            clinician_user_id=UUID(doc_reg["user"]["id"]),
            organization_id=clinic_id,
            relationship_role="primary_physician",
            allowed_categories=[
                DataCategory.PROFILE,
                DataCategory.ALLERGIES,
                DataCategory.ENCOUNTERS,
                DataCategory.CARE_TASKS,
                DataCategory.DIABETES,
            ],
        ),
    )

    # 3. Doctor creates CareTask -> CareTaskCreated projects onto Patient Core timeline
    task = client.post(
        f"/api/v1/patients/{patient_id}/care-tasks",
        headers=doc_headers,
        json={
            "task_type": "follow_up_visit",
            "title": "Review CBC lab results",
            "due_at": (utc_now() + timedelta(days=5)).isoformat(),
        },
    )
    assert task.status_code == 201, task.text

    timeline = client.get(f"/api/v1/patients/{patient_id}/timeline", headers=pat_headers)
    assert timeline.status_code == 200
    assert any(item["event_type"] == "CareTaskCreated" for item in timeline.json()["items"])

    # 4. Doctor reads live roster + unified brief (real care-team, patient_core, and registry)
    roster = client.get("/api/v1/workspaces/doctor/patients", headers=doc_headers)
    assert roster.status_code == 200, roster.text
    roster_body = roster.json()
    assert len(roster_body["items"]) == 1
    assert roster_body["items"][0]["patient_id"] == str(patient_id)
    assert roster_body["items"][0]["display_name"] == "Sarah Benali"
    assert roster_body["items"][0]["open_task_count"] == 1
    assert roster_body["mock_sections"] == []

    brief = client.get(
        f"/api/v1/workspaces/doctor/patients/{patient_id}/brief",
        headers=doc_headers,
    )
    assert brief.status_code == 200, brief.text
    assert brief.json()["profile"]["display_name"] == "Sarah Benali"
    assert brief.json()["allergies"][0]["substance"] == "Penicillin"
    assert "active_medications" in brief.json()["withheld_sections"]
    assert brief.json()["mock_sections"] == []

    # 4b. Activate a Diabetes condition case (in-scope doctor via ConditionRegistry)
    cond = client.post(
        f"/api/v1/patients/{patient_id}/condition-cases",
        headers=doc_headers,
        json={"module_type": "diabetes"},
    )
    assert cond.status_code == 201, cond.text
    brief_with_case = client.get(
        f"/api/v1/workspaces/doctor/patients/{patient_id}/brief",
        headers=doc_headers,
    )
    assert brief_with_case.status_code == 200
    assert [c["module_type"] for c in brief_with_case.json()["active_condition_cases"]] == [
        "diabetes"
    ]

    # 5. Patient invokes AI Q&A / Consultation Prep (real PolicyEngine + draft status)
    prep = client.post(
        f"/api/v1/ai/patients/{patient_id}/consultation-prep",
        headers=pat_headers,
        json={"focus": "Upcoming visit"},
    )
    assert prep.status_code == 200, prep.text
    assert prep.json()["ai_status"] == "draft"

    # 6. Pharmacist strictly blocked across patient_core, coordination, brief, and AI
    for url, method in (
        (f"/api/v1/patients/{patient_id}/summary", "GET"),
        (f"/api/v1/patients/{patient_id}/care-tasks", "GET"),
        (f"/api/v1/workspaces/doctor/patients/{patient_id}/brief", "GET"),
    ):
        res = client.request(method, url, headers=pharm_headers)
        assert res.status_code == 403, (
            f"Expected 403 for pharmacist on {url}, got {res.status_code}"
        )

    ai_pharm = client.post(
        f"/api/v1/ai/patients/{patient_id}/qa",
        headers=pharm_headers,
        json={"question": "What are the allergies?"},
    )
    assert ai_pharm.status_code == 403
