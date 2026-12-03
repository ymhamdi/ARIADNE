"""Security & RBAC tests: auth, multi-role context, 5-gate PolicyEngine, consent revocation."""

from datetime import timedelta
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.service import AuditService
from app.modules.organizations.schemas import (
    CareTeamAssignmentCreate,
    OrganizationCreate,
    OrganizationMembershipCreate,
)
from app.modules.organizations.service import OrganizationService
from app.security.models import ConsentRecord
from app.security.policy import PolicyEngine
from app.shared.enums import AccessPurpose, ActorRole, DataCategory, GrantType, OrganizationType
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext
from app.shared.time import utc_now
from tests.helpers import auth_headers


def _register(client: TestClient, email: str, name: str, password: str = "StrongPass123!") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": name},
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_auth_register_login_and_refresh_rotation(client: TestClient) -> None:
    reg = _register(client, "sarah.benali@example.test", "Sarah Benali")
    user_id = reg["user"]["id"]

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "sarah.benali@example.test",
            "password": "StrongPass123!",
            "display_name": "Dup",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == ErrorCode.DUPLICATE_RESOURCE.value

    # Wrong password returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email_or_phone": "sarah.benali@example.test", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login + refresh rotation
    login = client.post(
        "/api/v1/auth/login",
        json={"email_or_phone": "sarah.benali@example.test", "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    refresh_1 = login.json()["refresh_token"]

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert refreshed.status_code == 200
    assert refreshed.json()["user"]["id"] == user_id

    # Reusing rotated refresh token must fail
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reused.status_code == 401


def test_role_context_spoofing_blocked(client: TestClient, seed_admin_and_org) -> None:
    _, org_id = seed_admin_and_org()
    patient = _register(client, "pat1@example.test", "Patient One")
    token = patient["access_token"]

    # Spoofing clinician role without org membership -> 403 ACCESS_DENIED_ROLE
    res = client.get(
        "/api/v1/auth/me",
        headers=auth_headers(token, role=ActorRole.CLINICIAN, org_id=org_id),
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value

    # Missing X-Organization-Id for clinician -> 403
    res_no_org = client.get(
        "/api/v1/auth/me",
        headers=auth_headers(token, role=ActorRole.CLINICIAN),
    )
    assert res_no_org.status_code == 403


def test_policy_engine_care_team_pharmacist_and_consent_revocation(
    client: TestClient,
    db_session: Session,
    seed_admin_and_org,
) -> None:
    _, clinic_id = seed_admin_and_org("Oncology Clinic Synthetic", OrganizationType.CLINIC)
    patient = _register(client, "sarah@example.test", "Sarah Synthetic")
    other_patient = _register(client, "other@example.test", "Other Patient")
    doctor = _register(client, "doctor@example.test", "Dr. Amira")
    pharmacist = _register(client, "pharm@example.test", "Pharm. Karim")
    caregiver = _register(client, "caregiver@example.test", "Caregiver Nadia")

    patient_id = UUID(patient["user"]["id"])
    other_patient_id = UUID(other_patient["user"]["id"])
    doctor_id = UUID(doctor["user"]["id"])
    pharmacist_id = UUID(pharmacist["user"]["id"])
    caregiver_id = UUID(caregiver["user"]["id"])

    org_service = OrganizationService(db_session)
    pharmacy_org = org_service.create_organization(
        OrganizationCreate(
            name="Pharmacie Centrale",
            org_type=OrganizationType.PHARMACY,
            city="Tunis",
        )
    )
    org_service.add_membership(
        clinic_id,
        OrganizationMembershipCreate(user_id=doctor_id, role=ActorRole.CLINICIAN),
    )
    org_service.add_membership(
        pharmacy_org.id,
        OrganizationMembershipCreate(user_id=pharmacist_id, role=ActorRole.PHARMACIST),
    )
    org_service.assign_care_team_member(
        patient_id,
        CareTeamAssignmentCreate(
            clinician_user_id=doctor_id,
            organization_id=clinic_id,
            relationship_role="primary_oncologist",
            allowed_categories=[
                DataCategory.PROFILE,
                DataCategory.CANCER,
                DataCategory.MEDICATIONS,
            ],
        ),
    )

    policy = PolicyEngine(
        db_session,
        org_service=org_service,
        audit_service=AuditService(db_session),
    )

    # 1. Patient self-access allowed; cross-patient blocked
    self_ctx = ActorContext(
        user_id=patient_id,
        active_role=ActorRole.PATIENT,
        purpose=AccessPurpose.SELF_MANAGEMENT,
        request_id="req_1",
    )
    decision = policy.authorize(
        self_ctx,
        patient_id=patient_id,
        action="summary.read",
        categories={DataCategory.CANCER},
        resource_type="summary",
    )
    assert decision.allowed is True

    try:
        policy.authorize(
            self_ctx,
            patient_id=other_patient_id,
            action="summary.read",
            categories={DataCategory.PROFILE},
            resource_type="summary",
        )
        raise AssertionError("Cross-patient access should have been denied")
    except WaselCareError as exc:
        assert exc.code == ErrorCode.ACCESS_DENIED_RELATIONSHIP

    # 2. Assigned clinician allowed for CANCER, denied for DIABETES (not in care_team scope)
    doc_ctx = ActorContext(
        user_id=doctor_id,
        active_role=ActorRole.CLINICIAN,
        organization_id=clinic_id,
        purpose=AccessPurpose.TREATMENT,
        request_id="req_2",
    )
    assert policy.get_allowed_categories(doc_ctx, patient_id=patient_id) == {
        DataCategory.PROFILE,
        DataCategory.CANCER,
        DataCategory.MEDICATIONS,
    }
    try:
        policy.authorize(
            doc_ctx,
            patient_id=patient_id,
            action="diabetes.read",
            categories={DataCategory.DIABETES},
            resource_type="diabetes_case",
        )
        raise AssertionError("Out-of-scope diabetes read should be denied")
    except WaselCareError as exc:
        assert exc.code == ErrorCode.ACCESS_DENIED_SCOPE

    # 3. Pharmacist strictly blocked from general patient categories
    pharm_ctx = ActorContext(
        user_id=pharmacist_id,
        active_role=ActorRole.PHARMACIST,
        organization_id=pharmacy_org.id,
        purpose=AccessPurpose.DISPENSING,
        request_id="req_3",
    )
    assert policy.get_allowed_categories(pharm_ctx, patient_id=patient_id) == set()
    try:
        policy.authorize(
            pharm_ctx,
            patient_id=patient_id,
            action="summary.read",
            categories={DataCategory.PROFILE},
            resource_type="summary",
        )
        raise AssertionError("Pharmacist general access must be denied")
    except WaselCareError as exc:
        assert exc.code == ErrorCode.ACCESS_DENIED_SCOPE

    # 4. Caregiver grant creation via HTTP, allowed action, and instant revocation
    grant_res = client.post(
        f"/api/v1/patients/{patient_id}/access-grants",
        headers=auth_headers(patient["access_token"], role=ActorRole.PATIENT),
        json={
            "grantee_user_id": str(caregiver_id),
            "grant_type": GrantType.CAREGIVER_DELEGATION.value,
            "permitted_actions": ["view_appointments"],
            "data_categories": [DataCategory.APPOINTMENTS.value],
            "purpose": AccessPurpose.CAREGIVER_SUPPORT.value,
            "valid_until": (utc_now() + timedelta(days=7)).isoformat(),
        },
    )
    assert grant_res.status_code == 201, grant_res.text
    grant_id = grant_res.json()["id"]

    cg_ctx = ActorContext(
        user_id=caregiver_id,
        active_role=ActorRole.CAREGIVER,
        purpose=AccessPurpose.CAREGIVER_SUPPORT,
        request_id="req_4",
    )
    assert policy.authorize(
        cg_ctx,
        patient_id=patient_id,
        action="view_appointments",
        categories={DataCategory.APPOINTMENTS},
        resource_type="appointment",
    ).allowed is True

    # Ungranted category (cancer) or action denied
    try:
        policy.authorize(
            cg_ctx,
            patient_id=patient_id,
            action="view_appointments",
            categories={DataCategory.CANCER},
            resource_type="cancer_case",
        )
        raise AssertionError("Caregiver cancer access should be denied")
    except WaselCareError as exc:
        assert exc.code == ErrorCode.ACCESS_DENIED_SCOPE

    # Revoke grant via HTTP -> ConsentRecord appended -> immediate 403 CONSENT_REVOKED_OR_EXPIRED
    revoke_res = client.delete(
        f"/api/v1/patients/{patient_id}/access-grants/{grant_id}",
        headers=auth_headers(patient["access_token"], role=ActorRole.PATIENT),
    )
    assert revoke_res.status_code == 200
    assert revoke_res.json()["status"] == "revoked"

    consent_rows = db_session.execute(
        select(ConsentRecord).where(ConsentRecord.grant_id == UUID(grant_id))
    ).scalars().all()
    assert [row.decision for row in consent_rows] == ["granted", "revoked"]

    try:
        policy.authorize(
            cg_ctx,
            patient_id=patient_id,
            action="view_appointments",
            categories={DataCategory.APPOINTMENTS},
            resource_type="appointment",
        )
        raise AssertionError("Revoked caregiver grant must fail")
    except WaselCareError as exc:
        assert exc.code == ErrorCode.CONSENT_REVOKED_OR_EXPIRED


def test_clinic_staff_access_follows_the_clinics_relationship(
    client: TestClient,
    seed_admin_and_org,
) -> None:
    """Staff schedule for patients their clinic treats, and never reach clinical records."""
    _, clinic_id = seed_admin_and_org()
    admin = client.post(
        "/api/v1/auth/login",
        json={"email_or_phone": "admin@waselcare.test", "password": "StrongPass123!"},
    ).json()
    admin_headers = auth_headers(admin["access_token"], role=ActorRole.ADMIN, org_id=clinic_id)
    other_clinic_id = client.post(
        "/api/v1/organizations",
        headers=admin_headers,
        json={"name": "Other Synthetic Clinic", "org_type": OrganizationType.CLINIC.value},
    ).json()["id"]

    def join(session: dict, org_id: object, role: ActorRole) -> dict[str, str]:
        headers = dict(admin_headers)
        if str(org_id) != str(clinic_id):
            headers.pop("X-Organization-Id")
        added = client.post(
            f"/api/v1/organizations/{org_id}/memberships",
            headers=headers,
            json={"user_id": session["user"]["id"], "role": role.value},
        )
        assert added.status_code == 201, added.text
        return auth_headers(session["access_token"], role=role, org_id=org_id)

    doctor = _register(client, "doc.staffrule@example.test", "Dr Synthetic")
    join(doctor, clinic_id, ActorRole.CLINICIAN)
    staff = join(
        _register(client, "staff.here@example.test", "Staff Here"),
        clinic_id,
        ActorRole.CLINIC_STAFF,
    )
    outsider = join(
        _register(client, "staff.there@example.test", "Staff There"),
        other_clinic_id,
        ActorRole.CLINIC_STAFF,
    )
    treated, untreated = (
        client.post(
            "/api/v1/patients", headers=staff, json={"first_name": name, "last_name": "Synthetic"}
        ).json()["patient"]["id"]
        for name in ("Treated", "Untreated")
    )
    care_team = {
        "clinician_user_id": doctor["user"]["id"],
        "organization_id": str(clinic_id),
        "relationship_role": "attending_clinician",
        "allowed_categories": [c.value for c in DataCategory],
    }

    def book(patient_id: str, headers: dict[str, str]) -> int:
        return client.post(
            f"/api/v1/patients/{patient_id}/appointments",
            headers=headers,
            json={
                "start_at": (utc_now() + timedelta(days=3)).isoformat(),
                "channel": "in_person",
                "location": "Room 1",
            },
        ).status_code

    assert book(treated, staff) == 403, "no clinician of the clinic treats this patient yet"
    assigned = client.post(
        f"/api/v1/patients/{treated}/care-team", headers=staff, json=care_team
    )
    assert assigned.status_code == 201, assigned.text

    assert book(treated, staff) == 201
    assert book(untreated, staff) == 403
    assert book(treated, outsider) == 403
    for path in ("medications", "allergies", "care-tasks", "encounters", "timeline"):
        res = client.get(f"/api/v1/patients/{treated}/{path}", headers=staff)
        leaked = res.status_code == 200 and (res.json().get("items") if path == "timeline" else 1)
        assert not leaked, f"{path}: {res.status_code} {res.text}"


def test_clinic_staff_access_stops_when_the_care_relationship_ended(
    client: TestClient,
    db_session: Session,
    seed_admin_and_org,
) -> None:
    _, clinic_id = seed_admin_and_org()
    doctor = _register(client, "doc.ended@example.test", "Dr Synthetic")
    org_service = OrganizationService(db_session)
    org_service.add_membership(
        clinic_id,
        OrganizationMembershipCreate(
            user_id=UUID(doctor["user"]["id"]), role=ActorRole.CLINICIAN
        ),
    )
    patient_id = UUID(_register(client, "pat.ended@example.test", "Pat")["user"]["id"])
    for end_at, expected in ((utc_now() - timedelta(days=1), False), (None, True)):
        org_service.assign_care_team_member(
            patient_id,
            CareTeamAssignmentCreate(
                clinician_user_id=UUID(doctor["user"]["id"]),
                organization_id=clinic_id,
                relationship_role="attending_clinician",
                allowed_categories=[DataCategory.PROFILE],
                end_at=end_at,
            ),
        )
        assert (
            org_service.has_active_care_team_in_organization(patient_id, clinic_id) is expected
        )
    assert org_service.has_active_care_team_in_organization(patient_id, None) is False
