"""Integration smoke tests for health, organizations, care teams, and audit history."""

from fastapi.testclient import TestClient

from app.shared.enums import ActorRole, DataCategory, OrganizationType
from tests.helpers import auth_headers


def test_health_and_organizations_and_audit_flow(client: TestClient, seed_admin_and_org) -> None:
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

    # Clinician inspecting access-history sees only their own events (0 here since admin assigned)
    doc_history = client.get(
        f"/api/v1/patients/{pat_id}/access-history",
        headers=auth_headers(doc["access_token"], role=ActorRole.CLINICIAN, org_id=clinic_id),
    )
    assert doc_history.status_code == 200
    assert doc_history.json()["total"] == 0
