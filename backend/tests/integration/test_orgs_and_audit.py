"""Integration smoke tests for health, organizations, care teams, and audit history."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.audit.schemas import AuditEventCreate
from app.modules.audit.service import AuditService
from app.shared.enums import ActorRole, AuditOutcome, DataCategory, OrganizationType
from tests.helpers import auth_headers


def test_health_and_organizations_and_audit_flow(
    client: TestClient, db_session: Session, seed_admin_and_org
) -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["database"] == "ok"
    assert "X-Request-Id" in health.headers

    _admin_id, clinic_id = seed_admin_and_org()
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email_or_phone": "admin@waselcare.test", "password": "StrongPass123!"},
    ).json()
    admin_token = admin_login["access_token"]

    # Register synthetic patient and clinician
    pat = client.post(
        "/api/v1/auth/register",
        json={
            "email": "pat.audit@example.test",
            "password": "StrongPass123!",
            "display_name": "Pat Audit",
        },
    ).json()
    doc = client.post(
        "/api/v1/auth/register",
        json={
            "email": "doc.audit@example.test",
            "password": "StrongPass123!",
            "display_name": "Dr Audit",
        },
    ).json()

    # Non-admin blocked from creating organizations
    forbidden_org = client.post(
        "/api/v1/organizations",
        headers=auth_headers(pat["access_token"], role=ActorRole.PATIENT),
        json={"name": "Fake Clinic", "org_type": OrganizationType.CLINIC.value},
    )
    assert forbidden_org.status_code == 403

    # Admin creates new pharmacy org and assigns clinician to clinic
    new_org = client.post(
        "/api/v1/organizations",
        headers=auth_headers(admin_token, role=ActorRole.ADMIN, org_id=clinic_id),
        json={
            "name": "Pharmacy Ibn Sina",
            "org_type": OrganizationType.PHARMACY.value,
            "city": "Sfax",
        },
    )
    assert new_org.status_code == 201

    add_mem = client.post(
        f"/api/v1/organizations/{clinic_id}/memberships",
        headers=auth_headers(admin_token, role=ActorRole.ADMIN, org_id=clinic_id),
        json={"user_id": doc["user"]["id"], "role": ActorRole.CLINICIAN.value},
    )
    assert add_mem.status_code == 201

    # Admin assigns clinician to patient's care team (writes AuditEvent)
    pat_id = pat["user"]["id"]
    assign = client.post(
        f"/api/v1/patients/{pat_id}/care-team",
        headers=auth_headers(admin_token, role=ActorRole.ADMIN, org_id=clinic_id),
        json={
            "clinician_user_id": doc["user"]["id"],
            "organization_id": str(clinic_id),
            "relationship_role": "attending_physician",
            "allowed_categories": [DataCategory.PROFILE.value],
        },
    )
    assert assign.status_code == 201

    # Patient inspects own access-history -> sees care_team.assigned event
    history = client.get(
        f"/api/v1/patients/{pat_id}/access-history",
        headers=auth_headers(pat["access_token"], role=ActorRole.PATIENT),
    )
    assert history.status_code == 200
    assert history.json()["total"] >= 1
    assert history.json()["items"][0]["action"] == "care_team.assigned"

    # The patient's own activity must not push other people's access off the first page.
    audit = AuditService(db_session)
    for actor_id in [UUID(pat_id)] * 30 + [None]:
        audit.record_event(
            AuditEventCreate(
                actor_user_id=actor_id,
                actor_role=ActorRole.PATIENT if actor_id else None,
                patient_id=UUID(pat_id),
                action="patient.me.read" if actor_id else "care_task.flag_status_unknown",
                resource_type="patient",
                outcome=AuditOutcome.ALLOWED,
                request_id="req_test",
            )
        )
    others = client.get(
        f"/api/v1/patients/{pat_id}/access-history?exclude_own=true",
        headers=auth_headers(pat["access_token"], role=ActorRole.PATIENT),
    ).json()
    assert [e["action"] for e in others["items"]] == [
        "care_task.flag_status_unknown",
        "care_team.assigned",
    ]
    assert others["total"] == 2

    # Clinician inspecting access-history sees only their own events (0 here since admin assigned)
    doc_history = client.get(
        f"/api/v1/patients/{pat_id}/access-history",
        headers=auth_headers(doc["access_token"], role=ActorRole.CLINICIAN, org_id=clinic_id),
    )
    assert doc_history.status_code == 200
    assert doc_history.json()["total"] == 0


def test_membership_list_names_members_and_stays_inside_the_organization(
    client: TestClient, seed_admin_and_org
) -> None:
    _admin_id, clinic_id = seed_admin_and_org()
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email_or_phone": "admin@waselcare.test", "password": "StrongPass123!"},
    ).json()["access_token"]
    admin = auth_headers(admin_token, role=ActorRole.ADMIN, org_id=clinic_id)
    members_url = f"/api/v1/organizations/{clinic_id}/memberships"

    tokens = {}
    for name, role in (
        ("Dr Zied Synthetic", ActorRole.CLINICIAN),
        ("Dr Amel Synthetic", ActorRole.CLINICIAN),
        ("Staff Synthetic", ActorRole.CLINIC_STAFF),
    ):
        session = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"{name.split()[1].lower()}.{role.value}@example.test",
                "password": "StrongPass123!",
                "display_name": name,
            },
        ).json()
        added = client.post(
            members_url,
            headers=admin,
            json={"user_id": session["user"]["id"], "role": role.value},
        )
        assert added.status_code == 201
        tokens[name] = session["access_token"]

    staff = auth_headers(tokens["Staff Synthetic"], role=ActorRole.CLINIC_STAFF, org_id=clinic_id)
    clinicians = client.get(members_url, headers=staff, params={"role": "clinician"})
    assert clinicians.status_code == 200
    assert [m["display_name"] for m in clinicians.json()] == [
        "Dr Amel Synthetic",
        "Dr Zied Synthetic",
    ]

    other_org = client.post(
        "/api/v1/organizations",
        headers=admin,
        json={"name": "Other Synthetic Clinic", "org_type": OrganizationType.CLINIC.value},
    ).json()["id"]
    outside = client.get(f"/api/v1/organizations/{other_org}/memberships", headers=staff)
    assert outside.status_code == 403
    as_patient = auth_headers(tokens["Dr Amel Synthetic"], role=ActorRole.PATIENT)
    assert client.get(members_url, headers=as_patient).status_code == 403
