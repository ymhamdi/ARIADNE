"""Unit & lifecycle tests for `caregivers` invitations, acceptance, and ConsentRevoked."""

from datetime import timedelta
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.events.bus import InProcessEventBus
from app.events.schemas import DomainEvent
from app.modules.audit.models import AuditEvent
from app.modules.caregivers.events import register_caregivers_event_handlers
from app.modules.caregivers.models import CaregiverInvitation
from app.security.models import ConsentRecord, PatientAccessGrant
from app.shared.enums import ActorRole, GrantStatus, GrantType
from app.shared.errors import ErrorCode
from app.shared.time import utc_now
from tests.caregivers.conftest import create_patient_via_api, create_user, make_headers


def test_caregiver_invitation_create_accept_and_single_use(
    cg_client: TestClient,
    db_session: Session,
) -> None:
    p_user = create_user(db_session, email="pat.cg.unit@waselcare.test", display_name="Pat Unit")
    cg_user = create_user(db_session, email="nadia.cg.unit@waselcare.test", display_name="Nadia CG")
    other_user = create_user(db_session, email="other.cg@waselcare.test", display_name="Other User")

    patient_id = create_patient_via_api(cg_client, p_user.id)
    pat_headers = make_headers(p_user.id, role=ActorRole.PATIENT)

    valid_until = (utc_now() + timedelta(days=14)).isoformat()
    create_res = cg_client.post(
        f"/api/v1/patients/{patient_id}/caregivers/invitations",
        headers=pat_headers,
        json={
            "invited_contact": "nadia.cg.unit@waselcare.test",
            "relationship_label": "sister",
            "requested_actions": ["view_appointments", "manage_reminders"],
            "requested_categories": ["appointments", "care_tasks"],
            "valid_until": valid_until,
        },
    )
    assert create_res.status_code == 201, create_res.text
    body = create_res.json()
    raw_token = body["invitation_token"]
    inv_id = UUID(body["invitation"]["id"])
    assert body["invitation"]["status"] == "pending"
    assert body["invitation"]["requested_actions"] == ["view_appointments", "manage_reminders"]
    assert body["invitation"]["requested_categories"] == ["appointments", "care_tasks"]

    # Stored token must be hashed, never plaintext
    db_inv = db_session.execute(
        select(CaregiverInvitation).where(CaregiverInvitation.id == inv_id)
    ).scalar_one()
    assert db_inv.token_hash != raw_token

    # Listing invitations never returns raw token
    list_res = cg_client.get(
        f"/api/v1/patients/{patient_id}/caregivers/invitations",
        headers=pat_headers,
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert "invitation_token" not in list_res.json()[0]
    assert "token_hash" not in list_res.json()[0]

    # Caregiver accepts invitation -> creates PatientAccessGrant + ConsentRecord
    cg_headers = make_headers(cg_user.id, role=ActorRole.CAREGIVER)
    accept_res = cg_client.post(
        f"/api/v1/caregivers/invitations/{raw_token}/accept",
        headers=cg_headers,
    )
    assert accept_res.status_code == 200, accept_res.text
    acc = accept_res.json()
    assert acc["invitation"]["status"] == "accepted"
    assert acc["invitation"]["accepted_by_user_id"] == str(cg_user.id)
    grant_id = UUID(acc["grant"]["id"])
    assert acc["grant"]["grant_type"] == GrantType.CAREGIVER_DELEGATION.value
    assert acc["grant"]["grantee_user_id"] == str(cg_user.id)
    assert acc["grant"]["data_categories"] == ["appointments", "care_tasks"]
    assert acc["grant"]["permitted_actions"] == ["view_appointments", "manage_reminders"]

    grant_row = db_session.execute(
        select(PatientAccessGrant).where(PatientAccessGrant.id == grant_id)
    ).scalar_one()
    assert grant_row.status == GrantStatus.ACTIVE.value
    consent_row = db_session.execute(
        select(ConsentRecord).where(ConsentRecord.grant_id == grant_id)
    ).scalar_one()
    assert consent_row.decision == "granted"

    # Audit trail records both invitation creation and acceptance
    audit_actions = [
        row.action
        for row in db_session.execute(
            select(AuditEvent).where(AuditEvent.patient_id == UUID(patient_id))
        )
        .scalars()
        .all()
    ]
    assert "caregiver.invitation.create" in audit_actions
    assert "caregiver.invitation.accept" in audit_actions

    # Single-use enforcement: second acceptance fails with 400 INVALID_STATE_TRANSITION
    reuse_res = cg_client.post(
        f"/api/v1/caregivers/invitations/{raw_token}/accept",
        headers=make_headers(other_user.id, role=ActorRole.CAREGIVER),
    )
    assert reuse_res.status_code == 400
    assert reuse_res.json()["error"]["code"] == ErrorCode.INVALID_STATE_TRANSITION.value


def test_wildcard_and_full_access_scopes_rejected(
    cg_client: TestClient,
    db_session: Session,
) -> None:
    p_user = create_user(db_session, email="pat.wild@waselcare.test", display_name="Pat Wild")
    patient_id = create_patient_via_api(cg_client, p_user.id)
    pat_headers = make_headers(p_user.id, role=ActorRole.PATIENT)

    bad_payloads = [
        {
            "invited_contact": "cg1@waselcare.test",
            "requested_actions": ["full_access"],
            "requested_categories": ["appointments"],
        },
        {
            "invited_contact": "cg2@waselcare.test",
            "requested_actions": ["*"],
            "requested_categories": ["appointments"],
        },
        {
            "invited_contact": "cg3@waselcare.test",
            "requested_actions": ["view_appointments"],
            "requested_categories": ["full_access"],
        },
        {
            "invited_contact": "cg4@waselcare.test",
            "requested_actions": ["view_appointments"],
            "requested_categories": ["*"],
        },
        {
            "invited_contact": "cg5@waselcare.test",
            "requested_actions": ["view_appointments"],
            "requested_categories": ["unknown_category"],
        },
        {
            "invited_contact": "cg6@waselcare.test",
            "requested_actions": ["view_appointments"],
            "requested_categories": ["appointments"],
            "valid_until": (utc_now() - timedelta(hours=1)).isoformat(),
        },
    ]

    for payload in bad_payloads:
        res = cg_client.post(
            f"/api/v1/patients/{patient_id}/caregivers/invitations",
            headers=pat_headers,
            json=payload,
        )
        assert res.status_code == 400, (
            f"Expected 400 for {payload}, got {res.status_code}: {res.text}"
        )
        assert res.json()["error"]["code"] == ErrorCode.VALIDATION_ERROR.value


def test_expired_invitation_cannot_be_accepted(
    cg_client: TestClient,
    db_session: Session,
) -> None:
    p_user = create_user(db_session, email="pat.exp@waselcare.test", display_name="Pat Exp")
    cg_user = create_user(db_session, email="cg.exp@waselcare.test", display_name="CG Exp")
    patient_id = create_patient_via_api(cg_client, p_user.id)

    create_res = cg_client.post(
        f"/api/v1/patients/{patient_id}/caregivers/invitations",
        headers=make_headers(p_user.id, role=ActorRole.PATIENT),
        json={
            "invited_contact": "cg.exp@waselcare.test",
            "requested_actions": ["view_appointments"],
            "requested_categories": ["appointments"],
        },
    )
    assert create_res.status_code == 201
    inv_id = UUID(create_res.json()["invitation"]["id"])
    raw_token = create_res.json()["invitation_token"]

    # Expire the invitation in DB
    db_inv = db_session.execute(
        select(CaregiverInvitation).where(CaregiverInvitation.id == inv_id)
    ).scalar_one()
    db_inv.expires_at = utc_now() - timedelta(minutes=5)
    db_session.commit()

    accept_res = cg_client.post(
        f"/api/v1/caregivers/invitations/{raw_token}/accept",
        headers=make_headers(cg_user.id, role=ActorRole.CAREGIVER),
    )
    assert accept_res.status_code == 403
    assert accept_res.json()["error"]["code"] == ErrorCode.CONSENT_REVOKED_OR_EXPIRED.value

    db_session.expire_all()
    refreshed = db_session.execute(
        select(CaregiverInvitation).where(CaregiverInvitation.id == inv_id)
    ).scalar_one()
    assert refreshed.status == "expired"


def test_consent_revoked_event_marks_linked_invitation_revoked_idempotently(
    cg_client: TestClient,
    db_session: Session,
) -> None:
    p_user = create_user(db_session, email="pat.ev@waselcare.test", display_name="Pat Event")
    cg_user = create_user(db_session, email="cg.ev@waselcare.test", display_name="CG Event")
    patient_id = create_patient_via_api(cg_client, p_user.id)

    inv_res = cg_client.post(
        f"/api/v1/patients/{patient_id}/caregivers/invitations",
        headers=make_headers(p_user.id, role=ActorRole.PATIENT),
        json={
            "invited_contact": "cg.ev@waselcare.test",
            "requested_actions": ["view_appointments"],
            "requested_categories": ["appointments"],
        },
    )
    raw_token = inv_res.json()["invitation_token"]
    inv_id = UUID(inv_res.json()["invitation"]["id"])

    acc_res = cg_client.post(
        f"/api/v1/caregivers/invitations/{raw_token}/accept",
        headers=make_headers(cg_user.id, role=ActorRole.CAREGIVER),
    )
    grant_id = acc_res.json()["grant"]["id"]

    # Replay ConsentRevoked directly on a local bus wired to the test DB
    from sqlalchemy.orm import sessionmaker

    bus = InProcessEventBus()
    register_caregivers_event_handlers(
        bus,
        session_factory=sessionmaker(
            bind=db_session.get_bind(),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        ),
    )
    event = DomainEvent(
        event_name="ConsentRevoked",
        producer_module="security",
        actor_user_id=p_user.id,
        actor_role=ActorRole.PATIENT,
        patient_id=UUID(patient_id),
        payload={"grant_id": grant_id, "grant_type": GrantType.CAREGIVER_DELEGATION.value},
    )
    bus.publish(event)
    bus.publish(event)

    db_session.expire_all()
    refreshed = db_session.execute(
        select(CaregiverInvitation).where(CaregiverInvitation.id == inv_id)
    ).scalar_one()
    assert refreshed.status == "revoked"
    assert refreshed.revoked_at is not None


def test_caregiver_lists_only_people_who_still_share_access(
    cg_client: TestClient,
    db_session: Session,
) -> None:
    caregiver = create_user(db_session, email="list.cg@waselcare.test", display_name="List CG")
    other = create_user(db_session, email="list.other@waselcare.test", display_name="Other CG")
    cg_headers = make_headers(caregiver.id, role=ActorRole.CAREGIVER)
    list_url = "/api/v1/caregivers/patients"
    assert cg_client.get(list_url, headers=cg_headers).json() == []

    grants: dict[str, tuple[str, dict[str, str], str]] = {}
    for first_name in ("Kept", "Revoked", "Expired"):
        owner = create_user(
            db_session, email=f"{first_name.lower()}.p@waselcare.test", display_name=first_name
        )
        patient_id = create_patient_via_api(cg_client, owner.id, first_name=first_name)
        pat_headers = make_headers(owner.id, role=ActorRole.PATIENT)
        token = cg_client.post(
            f"/api/v1/patients/{patient_id}/caregivers/invitations",
            headers=pat_headers,
            json={
                "invited_contact": "list.cg@waselcare.test",
                "requested_actions": ["view_care_tasks"],
                "requested_categories": ["care_tasks"],
                "valid_until": (utc_now() + timedelta(days=3)).isoformat(),
            },
        ).json()["invitation_token"]
        accepted = cg_client.post(
            f"/api/v1/caregivers/invitations/{token}/accept", headers=cg_headers
        )
        assert accepted.status_code == 200, accepted.text
        grants[first_name] = (patient_id, pat_headers, accepted.json()["grant"]["id"])

    patient_id, pat_headers, grant_id = grants["Revoked"]
    revoked = cg_client.delete(
        f"/api/v1/patients/{patient_id}/access-grants/{grant_id}", headers=pat_headers
    )
    assert revoked.status_code == 200
    expired = db_session.get(PatientAccessGrant, UUID(grants["Expired"][2]))
    assert expired is not None
    expired.valid_until = utc_now() - timedelta(minutes=1)
    db_session.commit()

    listed = cg_client.get(list_url, headers=cg_headers)
    assert listed.status_code == 200
    assert [link["patient_id"] for link in listed.json()] == [grants["Kept"][0]]
    link = listed.json()[0]
    assert link["patient_initials"] == "K. B."
    assert link["permitted_actions"] == ["view_care_tasks"]
    assert link["data_categories"] == ["care_tasks"]
    assert "Kept" not in listed.text

    other_headers = make_headers(other.id, role=ActorRole.CAREGIVER)
    assert cg_client.get(list_url, headers=other_headers).json() == []
    as_patient = cg_client.get(list_url, headers=make_headers(caregiver.id, role=ActorRole.PATIENT))
    assert as_patient.status_code == 403
