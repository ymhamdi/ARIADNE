"""Tests for Member 1 `condition_registry` endpoints, RBAC, scope filtering, and timeline."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.organizations.schemas import CareTeamAssignmentCreate, OrganizationMembershipCreate
from app.modules.organizations.service import OrganizationService
from app.shared.enums import ActorRole, DataCategory
from tests.helpers import auth_headers


def _setup_multi_condition_actors(client: TestClient, db_session: Session, seed_admin_and_org):
    _, clinic_id = seed_admin_and_org()

    pat = client.post(
        "/api/v1/auth/register",
        json={
            "email": "salma.cond@example.test",
            "password": "StrongPass123!",
            "display_name": "Salma Cond",
        },
    ).json()
    onco = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dr.onco.cond@example.test",
            "password": "StrongPass123!",
            "display_name": "Dr Onco",
        },
    ).json()
    endo = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dr.endo.cond@example.test",
            "password": "StrongPass123!",
            "display_name": "Dr Endo",
        },
    ).json()
    pharm = client.post(
        "/api/v1/auth/register",
        json={
            "email": "pharm.cond@example.test",
            "password": "StrongPass123!",
            "display_name": "Pharm Cond",
        },
    ).json()

    org_svc = OrganizationService(db_session)
    org_svc.add_membership(
        clinic_id,
        OrganizationMembershipCreate(user_id=UUID(onco["user"]["id"]), role=ActorRole.CLINICIAN),
    )
    org_svc.add_membership(
        clinic_id,
        OrganizationMembershipCreate(user_id=UUID(endo["user"]["id"]), role=ActorRole.CLINICIAN),
    )
    org_svc.add_membership(
        clinic_id,
        OrganizationMembershipCreate(user_id=UUID(pharm["user"]["id"]), role=ActorRole.PHARMACIST),
    )

    pat_h = auth_headers(pat["access_token"], role=ActorRole.PATIENT)
    onco_h = auth_headers(onco["access_token"], role=ActorRole.CLINICIAN, org_id=clinic_id)
    endo_h = auth_headers(endo["access_token"], role=ActorRole.CLINICIAN, org_id=clinic_id)
    pharm_h = auth_headers(pharm["access_token"], role=ActorRole.PHARMACIST, org_id=clinic_id)

    created = client.post(
        "/api/v1/patients",
        headers=pat_h,
        json={"first_name": "Salma", "last_name": "Mansour", "preferred_language": "fr"},
    )
    assert created.status_code == 201
    patient_id = UUID(created.json()["patient"]["id"])

    org_svc.assign_care_team_member(
        patient_id,
        CareTeamAssignmentCreate(
            clinician_user_id=UUID(onco["user"]["id"]),
            organization_id=clinic_id,
            relationship_role="oncologist",
            allowed_categories=[DataCategory.PROFILE, DataCategory.CANCER],
        ),
    )
    org_svc.assign_care_team_member(
        patient_id,
        CareTeamAssignmentCreate(
            clinician_user_id=UUID(endo["user"]["id"]),
            organization_id=clinic_id,
            relationship_role="endocrinologist",
            allowed_categories=[DataCategory.PROFILE, DataCategory.DIABETES],
        ),
    )
    return patient_id, pat_h, onco_h, endo_h, pharm_h


def test_condition_registry_activation_scope_isolation_and_lifecycle(
    client: TestClient,
    db_session: Session,
    seed_admin_and_org,
) -> None:
    patient_id, pat_h, onco_h, endo_h, pharm_h = _setup_multi_condition_actors(
        client, db_session, seed_admin_and_org
    )

    # Patient cannot activate condition cases directly (clinician/admin only)
    patient_post = client.post(
        f"/api/v1/patients/{patient_id}/condition-cases",
        headers=pat_h,
        json={"module_type": "cancer"},
    )
    assert patient_post.status_code == 403

    # Endocrinologist cannot activate cancer case (outside DIABETES scope)
    cross_scope = client.post(
        f"/api/v1/patients/{patient_id}/condition-cases",
        headers=endo_h,
        json={"module_type": "cancer"},
    )
    assert cross_scope.status_code == 403

    # Oncologist activates cancer case -> 201 + ConditionCaseActivated event on timeline
    cancer = client.post(
        f"/api/v1/patients/{patient_id}/condition-cases",
        headers=onco_h,
        json={"module_type": "cancer"},
    )
    assert cancer.status_code == 201, cancer.text
    cancer_id = cancer.json()["id"]
    assert cancer.json()["status"] == "active"

    # Duplicate open cancer case blocked -> 409
    dup = client.post(
        f"/api/v1/patients/{patient_id}/condition-cases",
        headers=onco_h,
        json={"module_type": "cancer"},
    )
    assert dup.status_code == 409

    # Endocrinologist activates diabetes case -> 201
    diabetes = client.post(
        f"/api/v1/patients/{patient_id}/condition-cases",
        headers=endo_h,
        json={"module_type": "diabetes"},
    )
    assert diabetes.status_code == 201, diabetes.text

    # Scope filtering: oncologist sees ONLY cancer; endocrinologist sees ONLY diabetes
    onco_list = client.get(f"/api/v1/patients/{patient_id}/condition-cases", headers=onco_h)
    assert onco_list.status_code == 200
    assert [c["module_type"] for c in onco_list.json()] == ["cancer"]

    endo_list = client.get(f"/api/v1/patients/{patient_id}/condition-cases", headers=endo_h)
    assert endo_list.status_code == 200
    assert [c["module_type"] for c in endo_list.json()] == ["diabetes"]

    # Patient sees BOTH cases and both timeline entries
    pat_list = client.get(f"/api/v1/patients/{patient_id}/condition-cases", headers=pat_h)
    assert pat_list.status_code == 200
    assert {c["module_type"] for c in pat_list.json()} == {"cancer", "diabetes"}

    timeline = client.get(f"/api/v1/patients/{patient_id}/timeline", headers=pat_h)
    assert timeline.status_code == 200
    activated_events = [
        i for i in timeline.json()["items"] if i["event_type"] == "ConditionCaseActivated"
    ]
    assert len(activated_events) == 2

    # Pharmacist strictly blocked
    assert client.get(
        f"/api/v1/patients/{patient_id}/condition-cases", headers=pharm_h
    ).status_code == 403
    assert client.post(
        f"/api/v1/patients/{patient_id}/condition-cases",
        headers=pharm_h,
        json={"module_type": "cancer"},
    ).status_code == 403

    # Transition cancer case -> closed sets closed_at; allows reopening new case later
    closed = client.patch(
        f"/api/v1/condition-cases/{cancer_id}",
        headers=onco_h,
        json={"status": "closed"},
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"
    assert closed.json()["closed_at"] is not None
