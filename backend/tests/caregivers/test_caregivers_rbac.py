"""RBAC & instant-revocation negative tests for `caregivers` endpoints."""

from datetime import timedelta
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.caregivers.models import CaregiverInvitation
from app.shared.enums import ActorRole, DataCategory, OrganizationType
from app.shared.errors import ErrorCode
from app.shared.time import utc_now
from tests.caregivers.conftest import (
    add_care_team,
    create_org_and_membership,
    create_patient_via_api,
    create_user,
    make_headers,
)


def test_unauthenticated_and_non_owner_invitation_access_blocked(
    cg_client: TestClient,
    db_session: Session,
) -> None:
    p1 = create_user(db_session, email="p1.cgrbac@waselcare.test", display_name="Patient One")
    p2 = create_user(db_session, email="p2.cgrbac@waselcare.test", display_name="Patient Two")
    doc = create_user(db_session, email="doc.cgrbac@waselcare.test", display_name="Dr. Amira")
    pharm = create_user(db_session, email="pharm.cgrbac@waselcare.test", display_name="Pharm Karim")
    cg = create_user(db_session, email="cg.cgrbac@waselcare.test", display_name="Caregiver")

    clinic = create_org_and_membership(
        db_session,
        user_id=doc.id,
        role=ActorRole.CLINICIAN,
        org_name="Clinique RBAC",
        org_type=OrganizationType.CLINIC,
    )
    pharmacy = create_org_and_membership(
        db_session,
        user_id=pharm.id,
        role=ActorRole.PHARMACIST,
        org_name="Pharmacie RBAC",
        org_type=OrganizationType.PHARMACY,
    )

    p1_id = create_patient_via_api(cg_client, p1.id)
    add_care_team(
        db_session,
        patient_id=p1_id,
        clinician_user_id=doc.id,
        organization_id=clinic.id,
        allowed_categories=[DataCategory.PROFILE, DataCategory.APPOINTMENTS],
    )

    payload = {
        "invited_contact": "cg.cgrbac@waselcare.test",
        "requested_actions": ["view_appointments"],
        "requested_categories": ["appointments"],
    }

    # 401 when unauthenticated
    assert (
        cg_client.post(f"/api/v1/patients/{p1_id}/caregivers/invitations", json=payload).status_code
        == 401
    )
    assert cg_client.get(f"/api/v1/patients/{p1_id}/caregivers/invitations").status_code == 401
    assert cg_client.post("/api/v1/caregivers/invitations/fake-token/accept").status_code == 401
    assert cg_client.get(f"/api/v1/caregivers/patients/{p1_id}/summary").status_code == 401

    # Non-patient roles blocked from inviting/listing
    for headers in (
        make_headers(doc.id, role=ActorRole.CLINICIAN, org_id=clinic.id),
        make_headers(pharm.id, role=ActorRole.PHARMACIST, org_id=pharmacy.id),
        make_headers(cg.id, role=ActorRole.CAREGIVER),
    ):
        res_post = cg_client.post(
            f"/api/v1/patients/{p1_id}/caregivers/invitations",
            headers=headers,
            json=payload,
        )
        assert res_post.status_code == 403
        assert res_post.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value

        res_get = cg_client.get(
            f"/api/v1/patients/{p1_id}/caregivers/invitations",
            headers=headers,
        )
        assert res_get.status_code == 403
        assert res_get.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value

    # Cross-patient owner blocked
    p2_headers = make_headers(p2.id, role=ActorRole.PATIENT)
    cross_post = cg_client.post(
        f"/api/v1/patients/{p1_id}/caregivers/invitations",
        headers=p2_headers,
        json=payload,
    )
    assert cross_post.status_code == 403
    assert cross_post.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_RELATIONSHIP.value

    # Create valid invite; ensure patient cannot self-accept and clinician cannot accept
    inv = cg_client.post(
        f"/api/v1/patients/{p1_id}/caregivers/invitations",
        headers=make_headers(p1.id, role=ActorRole.PATIENT),
        json=payload,
    ).json()
    token = inv["invitation_token"]

    self_acc = cg_client.post(
        f"/api/v1/caregivers/invitations/{token}/accept",
        headers=make_headers(p1.id, role=ActorRole.PATIENT),
    )
    assert self_acc.status_code == 400
    assert self_acc.json()["error"]["code"] == ErrorCode.VALIDATION_ERROR.value

    doc_acc = cg_client.post(
        f"/api/v1/caregivers/invitations/{token}/accept",
        headers=make_headers(doc.id, role=ActorRole.CLINICIAN, org_id=clinic.id),
    )
    assert doc_acc.status_code == 403
    assert doc_acc.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value


def test_caregiver_summary_scope_filtering_and_instant_revocation(
    cg_client: TestClient,
    db_session: Session,
) -> None:
    p_user = create_user(db_session, email="pat.scope@waselcare.test", display_name="Pat Scope")
    doc_user = create_user(db_session, email="doc.scope@waselcare.test", display_name="Dr. Scope")
    cg_user = create_user(db_session, email="cg.scope@waselcare.test", display_name="CG Scope")

    clinic = create_org_and_membership(
        db_session,
        user_id=doc_user.id,
        role=ActorRole.CLINICIAN,
        org_name="Clinique Scope",
    )
    patient_id = create_patient_via_api(
        cg_client,
        p_user.id,
        first_name="Mouna",
        last_name="Zidi",
    )
    pat_headers = make_headers(p_user.id, role=ActorRole.PATIENT)
    doc_headers = make_headers(doc_user.id, role=ActorRole.CLINICIAN, org_id=clinic.id)

    add_care_team(
        db_session,
        patient_id=patient_id,
        clinician_user_id=doc_user.id,
        organization_id=clinic.id,
        allowed_categories=[
            DataCategory.PROFILE,
            DataCategory.ALLERGIES,
            DataCategory.GENERAL_CONDITIONS,
            DataCategory.APPOINTMENTS,
            DataCategory.CARE_TASKS,
        ],
    )

    # Seed clinical data across granted and ungranted categories
    assert (
        cg_client.post(
            f"/api/v1/patients/{patient_id}/allergies",
            headers=pat_headers,
            json={"substance": "Penicillin", "severity": "severe"},
        ).status_code
        == 201
    )
    assert (
        cg_client.post(
            f"/api/v1/patients/{patient_id}/conditions",
            headers=doc_headers,
            json={"label": "Type 2 Diabetes"},
        ).status_code
        == 201
    )
    assert (
        cg_client.post(
            f"/api/v1/patients/{patient_id}/appointments",
            headers=doc_headers,
            json={
                "clinician_user_id": str(doc_user.id),
                "start_at": (utc_now() + timedelta(days=3)).isoformat(),
                "channel": "in_person",
                "location": "Room 4B",
            },
        ).status_code
        == 201
    )
    assert (
        cg_client.post(
            f"/api/v1/patients/{patient_id}/care-tasks",
            headers=doc_headers,
            json={
                "task_type": "follow_up_visit",
                "title": "Fasting blood draw",
                "due_at": (utc_now() + timedelta(days=2)).isoformat(),
            },
        ).status_code
        == 201
    )

    # Invite caregiver for appointments + allergies ONLY (no care_tasks, no conditions, no profile)
    inv_res = cg_client.post(
        f"/api/v1/patients/{patient_id}/caregivers/invitations",
        headers=pat_headers,
        json={
            "invited_contact": "cg.scope@waselcare.test",
            "requested_actions": ["view_appointments", "allergies.read"],
            "requested_categories": ["appointments", "allergies"],
        },
    )
    assert inv_res.status_code == 201
    raw_token = inv_res.json()["invitation_token"]
    inv_id = UUID(inv_res.json()["invitation"]["id"])

    cg_headers = make_headers(cg_user.id, role=ActorRole.CAREGIVER)

    # Before accepting, caregiver summary is denied
    pre_res = cg_client.get(
        f"/api/v1/caregivers/patients/{patient_id}/summary",
        headers=cg_headers,
    )
    assert pre_res.status_code == 403
    assert pre_res.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_RELATIONSHIP.value

    acc_res = cg_client.post(
        f"/api/v1/caregivers/invitations/{raw_token}/accept",
        headers=cg_headers,
    )
    assert acc_res.status_code == 200
    grant_id = acc_res.json()["grant"]["id"]

    # Granted summary succeeds and strictly strips ungranted categories
    sum_res = cg_client.get(
        f"/api/v1/caregivers/patients/{patient_id}/summary",
        headers=cg_headers,
    )
    assert sum_res.status_code == 200, sum_res.text
    summary = sum_res.json()
    assert summary["patient_initials"] == "M. Z."
    assert summary["allowed_categories"] == ["allergies", "appointments"]
    assert len(summary["upcoming_appointments"]) == 1
    assert summary["care_tasks"] == []
    assert summary["patient_summary"]["profile"] is None
    assert len(summary["patient_summary"]["allergies"]) == 1
    assert summary["patient_summary"]["conditions"] == []

    # Filtering to an ungranted category fails with 403 ACCESS_DENIED_SCOPE
    for ungranted in ("cancer", "care_tasks", "general_conditions"):
        denied_cat = cg_client.get(
            f"/api/v1/caregivers/patients/{patient_id}/summary?category={ungranted}",
            headers=cg_headers,
        )
        assert denied_cat.status_code == 403
        assert denied_cat.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_SCOPE.value

    # Patient cannot call caregiver summary endpoint with PATIENT role
    pat_cg_summary = cg_client.get(
        f"/api/v1/caregivers/patients/{patient_id}/summary",
        headers=pat_headers,
    )
    assert pat_cg_summary.status_code == 403
    assert pat_cg_summary.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value

    # Patient revokes grant via Member 1 endpoint -> caregiver immediately blocked
    revoke_res = cg_client.delete(
        f"/api/v1/patients/{patient_id}/access-grants/{grant_id}",
        headers=pat_headers,
    )
    assert revoke_res.status_code == 200
    assert revoke_res.json()["status"] == "revoked"

    # Linked invitation marked revoked by ConsentRevoked subscriber
    db_session.expire_all()
    inv_row = db_session.execute(
        select(CaregiverInvitation).where(CaregiverInvitation.id == inv_id)
    ).scalar_one()
    assert inv_row.status == "revoked"

    post_revoke_sum = cg_client.get(
        f"/api/v1/caregivers/patients/{patient_id}/summary",
        headers=cg_headers,
    )
    assert post_revoke_sum.status_code == 403
    assert post_revoke_sum.json()["error"]["code"] == ErrorCode.CONSENT_REVOKED_OR_EXPIRED.value

    post_revoke_allergies = cg_client.get(
        f"/api/v1/patients/{patient_id}/allergies",
        headers=cg_headers,
    )
    assert post_revoke_allergies.status_code == 403
    assert (
        post_revoke_allergies.json()["error"]["code"] == ErrorCode.CONSENT_REVOKED_OR_EXPIRED.value
    )


def test_caregiver_summary_enforces_permitted_actions_in_addition_to_categories(
    cg_client: TestClient,
    db_session: Session,
) -> None:
    """Category granted without matching read/summary action does not expose records."""
    p_user = create_user(db_session, email="pat.act2@waselcare.test", display_name="Pat Act")
    cg_user = create_user(db_session, email="cg.act2@waselcare.test", display_name="CG Act")
    patient_id = create_patient_via_api(cg_client, p_user.id)
    pat_headers = make_headers(p_user.id, role=ActorRole.PATIENT)
    cg_headers = make_headers(cg_user.id, role=ActorRole.CAREGIVER)

    assert (
        cg_client.post(
            f"/api/v1/patients/{patient_id}/allergies",
            headers=pat_headers,
            json={"substance": "Peanuts", "severity": "moderate"},
        ).status_code
        == 201
    )

    inv_res = cg_client.post(
        f"/api/v1/patients/{patient_id}/caregivers/invitations",
        headers=pat_headers,
        json={
            "invited_contact": "cg.act2@waselcare.test",
            "requested_actions": ["view_appointments"],
            "requested_categories": ["appointments", "allergies"],
        },
    )
    assert inv_res.status_code == 201
    raw_token = inv_res.json()["invitation_token"]

    assert (
        cg_client.post(
            f"/api/v1/caregivers/invitations/{raw_token}/accept",
            headers=cg_headers,
        ).status_code
        == 200
    )

    summary_res = cg_client.get(
        f"/api/v1/caregivers/patients/{patient_id}/summary",
        headers=cg_headers,
    )
    assert summary_res.status_code == 200
    assert summary_res.json()["patient_summary"]["allergies"] == []
