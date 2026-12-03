"""RBAC & consent negative tests for `patient_core` endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.shared.enums import ActorRole, DataCategory, OrganizationType
from tests.patient_core.conftest import (
    add_caregiver_grant,
    create_org_and_membership,
    create_user,
    make_headers,
)


def test_unauthenticated_and_cross_patient_access_blocked(
    pc_client: TestClient,
    db_session: Session,
) -> None:
    p1_user = create_user(db_session, email="p1.rbac@waselcare.test", display_name="Patient One")
    p2_user = create_user(db_session, email="p2.rbac@waselcare.test", display_name="Patient Two")

    p1_res = pc_client.post(
        "/api/v1/patients",
        json={"first_name": "One", "last_name": "Patient"},
        headers=make_headers(p1_user.id, role=ActorRole.PATIENT),
    )
    p1_id = p1_res.json()["patient"]["id"]

    # Unauthenticated
    unauth = pc_client.get(f"/api/v1/patients/{p1_id}/summary")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "AUTH_TOKEN_MISSING"

    # Cross-patient read & write
    p2_headers = make_headers(p2_user.id, role=ActorRole.PATIENT)
    assert pc_client.get(f"/api/v1/patients/{p1_id}/summary", headers=p2_headers).status_code == 403
    assert (
        pc_client.post(
            f"/api/v1/patients/{p1_id}/allergies",
            json={"substance": "Latex", "severity": "mild"},
            headers=p2_headers,
        ).status_code
        == 403
    )


def test_pharmacist_blocked_from_patient_core(
    pc_client: TestClient,
    db_session: Session,
) -> None:
    p_user = create_user(db_session, email="pat.pharm@waselcare.test", display_name="Pat Pharm")
    pharm_user = create_user(db_session, email="pharm.pc@waselcare.test", display_name="Pharmacist")
    pharm_org = create_org_and_membership(
        db_session,
        user_id=pharm_user.id,
        role=ActorRole.PHARMACIST,
        org_name="Pharmacie Centrale Synthetic",
        org_type=OrganizationType.PHARMACY,
    )

    p_res = pc_client.post(
        "/api/v1/patients",
        json={"first_name": "Karim", "last_name": "Sassi"},
        headers=make_headers(p_user.id, role=ActorRole.PATIENT),
    )
    patient_id = p_res.json()["patient"]["id"]
    pharm_headers = make_headers(pharm_user.id, role=ActorRole.PHARMACIST, org_id=pharm_org.id)

    for path in (
        f"/api/v1/patients/{patient_id}/summary",
        f"/api/v1/patients/{patient_id}/allergies",
        f"/api/v1/patients/{patient_id}/conditions",
        f"/api/v1/patients/{patient_id}/observations",
        f"/api/v1/patients/{patient_id}/encounters",
        f"/api/v1/patients/{patient_id}/timeline",
    ):
        res = pc_client.get(path, headers=pharm_headers)
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "ACCESS_DENIED_SCOPE"


def test_caregiver_restricted_to_granted_categories_and_actions(
    pc_client: TestClient,
    db_session: Session,
) -> None:
    p_user = create_user(db_session, email="pat.cg@waselcare.test", display_name="Pat CG")
    cg_user = create_user(db_session, email="cg.pc@waselcare.test", display_name="Caregiver")

    p_res = pc_client.post(
        "/api/v1/patients",
        json={"first_name": "Mouna", "last_name": "Zidi"},
        headers=make_headers(p_user.id, role=ActorRole.PATIENT),
    )
    patient_id = p_res.json()["patient"]["id"]

    add_caregiver_grant(
        db_session,
        patient_id=p_res.json()["patient"]["id"],
        grantee_user_id=cg_user.id,
        granted_by_user_id=p_user.id,
        data_categories=[DataCategory.ALLERGIES],
        permitted_actions=["allergies.read", "patient.summary.read"],
    )

    cg_headers = make_headers(cg_user.id, role=ActorRole.CAREGIVER)

    # Granted category succeeds
    ok_res = pc_client.get(f"/api/v1/patients/{patient_id}/allergies", headers=cg_headers)
    assert ok_res.status_code == 200

    # Summary succeeds but only returns granted categories
    sum_res = pc_client.get(f"/api/v1/patients/{patient_id}/summary", headers=cg_headers)
    assert sum_res.status_code == 200
    assert sum_res.json()["profile"] is None
    assert sum_res.json()["allowed_categories"] == ["allergies"]

    # Ungranted category blocked
    cond_res = pc_client.get(f"/api/v1/patients/{patient_id}/conditions", headers=cg_headers)
    assert cond_res.status_code == 403
    assert cond_res.json()["error"]["code"] == "ACCESS_DENIED_SCOPE"

    # Profile update blocked even if granted
    prof_res = pc_client.patch(
        f"/api/v1/patients/{patient_id}/profile",
        json={"blood_type": "A+"},
        headers=cg_headers,
    )
    assert prof_res.status_code == 403


def test_provisional_probe_and_patient_encounter_authoring_blocked(
    pc_client: TestClient,
    db_session: Session,
) -> None:
    staff = create_user(db_session, email="staff.probe@waselcare.test", display_name="Staff")
    org = create_org_and_membership(db_session, user_id=staff.id, role=ActorRole.CLINIC_STAFF)
    prov_res = pc_client.post(
        "/api/v1/patients",
        json={"first_name": "Provisional", "last_name": "Person"},
        headers=make_headers(staff.id, role=ActorRole.CLINIC_STAFF, org_id=org.id),
    )
    prov_id = prov_res.json()["patient"]["id"]

    outsider = create_user(db_session, email="outsider@waselcare.test", display_name="Outsider")
    outsider_headers = make_headers(outsider.id, role=ActorRole.PATIENT)
    assert (
        pc_client.get(f"/api/v1/patients/{prov_id}/summary", headers=outsider_headers).status_code
        == 403
    )

    # Patient cannot author encounters on their own record
    own_res = pc_client.post(
        "/api/v1/patients",
        json={"first_name": "Self", "last_name": "Author"},
        headers=outsider_headers,
    )
    own_id = own_res.json()["patient"]["id"]
    enc_res = pc_client.post(
        f"/api/v1/patients/{own_id}/encounters",
        json={"encounter_type": "consultation"},
        headers=outsider_headers,
    )
    assert enc_res.status_code == 403
    assert enc_res.json()["error"]["code"] == "ACCESS_DENIED_ROLE"
