"""Unit & workflow tests for `patient_core` registration, notes, and timeline."""

from datetime import timedelta
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.events.bus import get_event_bus
from app.events.schemas import DomainEvent
from app.modules.audit.service import AuditService
from app.modules.patient_core.events import use_patient_core_event_session
from app.modules.patient_core.models import Patient, TimelineEvent
from app.modules.patient_core.schemas import ConfirmedFactPromotionInput, TimelineEventCreate
from app.modules.patient_core.service import PatientCoreService
from app.shared.enums import ActorRole, DataCategory, OrganizationType, VerificationStatus
from app.shared.schemas import SourceReferenceDTO
from app.shared.time import utc_now
from tests.patient_core.conftest import (
    add_care_team,
    create_org_and_membership,
    create_user,
    make_headers,
)


def test_patient_self_registration_and_duplicate_blocked(
    pc_client: TestClient,
    db_session: Session,
) -> None:
    user = create_user(db_session, email="salma.self@waselcare.test", display_name="Salma Ben Ali")
    headers = make_headers(user.id, role=ActorRole.PATIENT)

    res = pc_client.post(
        "/api/v1/patients",
        json={
            "first_name": "Salma",
            "last_name": "Ben Ali",
            "blood_type": "O+",
            "preferred_language": "fr",
        },
        headers=headers,
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["patient"]["profile_status"] == "active"
    assert body["patient"]["user_id"] == str(user.id)
    assert body["claim_code"] is None

    dup = pc_client.post(
        "/api/v1/patients",
        json={"first_name": "Salma", "last_name": "Ben Ali"},
        headers=headers,
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_RESOURCE"


def test_provisional_registration_and_one_time_claim_flow(
    pc_client: TestClient,
    db_session: Session,
) -> None:
    staff = create_user(db_session, email="staff.reg@waselcare.test", display_name="Clinic Staff")
    clinician = create_user(db_session, email="dr.reg@waselcare.test", display_name="Dr. Amine")
    org = create_org_and_membership(
        db_session,
        user_id=staff.id,
        role=ActorRole.CLINIC_STAFF,
        org_type=OrganizationType.CLINIC,
    )
    from app.modules.organizations.models import OrganizationMembership

    db_session.add(
        OrganizationMembership(
            user_id=clinician.id,
            organization_id=org.id,
            role=ActorRole.CLINICIAN.value,
            status="active",
        )
    )
    db_session.commit()

    staff_headers = make_headers(staff.id, role=ActorRole.CLINIC_STAFF, org_id=org.id)
    res = pc_client.post(
        "/api/v1/patients",
        json={
            "first_name": "Youssef",
            "last_name": "Mansouri",
            "initial_clinician_user_id": str(clinician.id),
            "identifiers": [{"system": "CNAM", "value": "TN-998877"}],
        },
        headers=staff_headers,
    )
    assert res.status_code == 201, res.text
    body = res.json()
    patient_id = body["patient"]["id"]
    claim_code = body["claim_code"]
    assert body["patient"]["profile_status"] == "provisional"
    assert body["patient"]["user_id"] is None
    assert claim_code is not None
    assert len(body["identifiers"]) == 1

    # Patient claims provisional record
    patient_user = create_user(
        db_session,
        email="youssef.claim@waselcare.test",
        display_name="Youssef Mansouri",
    )
    patient_headers = make_headers(patient_user.id, role=ActorRole.PATIENT)
    claim_res = pc_client.post(
        "/api/v1/patients/claim",
        json={"claim_code": claim_code},
        headers=patient_headers,
    )
    assert claim_res.status_code == 200, claim_res.text
    assert claim_res.json()["patient"]["profile_status"] == "active"
    assert claim_res.json()["patient"]["user_id"] == str(patient_user.id)

    # Reusing same claim code fails
    other_user = create_user(
        db_session,
        email="other.claim@waselcare.test",
        display_name="Other User",
    )
    reuse_res = pc_client.post(
        "/api/v1/patients/claim",
        json={"claim_code": claim_code},
        headers=make_headers(other_user.id, role=ActorRole.PATIENT),
    )
    assert reuse_res.status_code == 404

    # Expired claim code rejected
    res2 = pc_client.post(
        "/api/v1/patients",
        json={"first_name": "Nadia", "last_name": "Trabelsi"},
        headers=staff_headers,
    )
    assert res2.status_code == 201
    expired_patient = db_session.execute(
        select(Patient).where(Patient.id == UUID(res2.json()["patient"]["id"]))
    ).scalar_one()
    expired_patient.claim_code_expires_at = utc_now() - timedelta(days=1)
    db_session.commit()

    exp_res = pc_client.post(
        "/api/v1/patients/claim",
        json={"claim_code": res2.json()["claim_code"]},
        headers=make_headers(other_user.id, role=ActorRole.PATIENT),
    )
    assert exp_res.status_code == 400
    assert exp_res.json()["error"]["code"] == "INVALID_STATE_TRANSITION"

    # Initial clinician can read summary
    clinician_headers = make_headers(clinician.id, role=ActorRole.CLINICIAN, org_id=org.id)
    sum_res = pc_client.get(f"/api/v1/patients/{patient_id}/summary", headers=clinician_headers)
    assert sum_res.status_code == 200


def test_clinical_note_ai_draft_immutability_and_addendum_flow(
    pc_client: TestClient,
    db_session: Session,
) -> None:
    patient_user = create_user(db_session, email="pat.note@waselcare.test", display_name="Pat Note")
    clinician = create_user(db_session, email="doc.note@waselcare.test", display_name="Dr. Note")
    org = create_org_and_membership(
        db_session,
        user_id=clinician.id,
        role=ActorRole.CLINICIAN,
    )

    p_res = pc_client.post(
        "/api/v1/patients",
        json={"first_name": "Amira", "last_name": "Khelifi"},
        headers=make_headers(patient_user.id, role=ActorRole.PATIENT),
    )
    patient_id = UUID(p_res.json()["patient"]["id"])
    add_care_team(
        db_session,
        patient_id=p_res.json()["patient"]["id"],
        clinician_user_id=clinician.id,
        organization_id=org.id,
        allowed_categories=[DataCategory.PROFILE, DataCategory.ENCOUNTERS],
    )

    doc_headers = make_headers(clinician.id, role=ActorRole.CLINICIAN, org_id=org.id)
    enc_res = pc_client.post(
        f"/api/v1/patients/{patient_id}/encounters",
        json={"encounter_type": "consultation", "reason": "Follow-up"},
        headers=doc_headers,
    )
    assert enc_res.status_code == 201
    encounter_id = enc_res.json()["id"]

    # AI-generated note MUST start as draft even if signature_status="signed" is sent
    ai_note_res = pc_client.post(
        f"/api/v1/encounters/{encounter_id}/notes",
        json={
            "note_type": "consultation",
            "body": "AI draft consultation note",
            "signature_status": "signed",
            "ai_generation_id": str(uuid4()),
        },
        headers=doc_headers,
    )
    assert ai_note_res.status_code == 201
    note_id = ai_note_res.json()["id"]
    assert ai_note_res.json()["signature_status"] == "draft"
    assert ai_note_res.json()["signed_at"] is None

    # Clinician edits draft
    patch_res = pc_client.patch(
        f"/api/v1/encounters/{encounter_id}/notes/{note_id}",
        json={"body": "Clinician-edited consultation note"},
        headers=doc_headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["body"] == "Clinician-edited consultation note"

    # Clinician explicitly signs note -> emits EncounterSigned -> TimelineEvent
    sign_res = pc_client.post(
        f"/api/v1/encounters/{encounter_id}/notes/{note_id}/sign",
        headers=doc_headers,
    )
    assert sign_res.status_code == 200
    assert sign_res.json()["signature_status"] == "signed"
    assert sign_res.json()["signed_at"] is not None

    # Signed note is immutable via PATCH and PUT
    for method in (pc_client.patch, pc_client.put):
        mut_res = method(
            f"/api/v1/encounters/{encounter_id}/notes/{note_id}",
            json={"body": "Illegal overwrite"},
            headers=doc_headers,
        )
        assert mut_res.status_code == 400
        assert mut_res.json()["error"]["code"] == "INVALID_STATE_TRANSITION"

    # Corrections use signed addenda
    addendum_res = pc_client.post(
        f"/api/v1/encounters/{encounter_id}/notes",
        json={
            "note_type": "addendum",
            "body": "Addendum: clarified dosage schedule",
            "signature_status": "signed",
            "parent_note_id": note_id,
        },
        headers=doc_headers,
    )
    assert addendum_res.status_code == 201
    assert addendum_res.json()["parent_note_id"] == note_id
    assert addendum_res.json()["signature_status"] == "signed"

    # Timeline contains EncounterSigned events
    tl_res = pc_client.get(
        f"/api/v1/patients/{patient_id}/timeline",
        headers=doc_headers,
    )
    assert tl_res.status_code == 200
    assert tl_res.json()["total"] == 2


def test_idempotent_timeline_upserts_and_fact_promotion(
    pc_client: TestClient,
    db_session: Session,
) -> None:
    patient_user = create_user(db_session, email="pat.tl@waselcare.test", display_name="Pat TL")
    p_res = pc_client.post(
        "/api/v1/patients",
        json={"first_name": "Leila", "last_name": "Gharbi"},
        headers=make_headers(patient_user.id, role=ActorRole.PATIENT),
    )
    patient_id = UUID(p_res.json()["patient"]["id"])

    bus = get_event_bus()
    svc = PatientCoreService(
        db_session,
        audit_service=AuditService(db_session),
        event_bus=bus,
    )

    source_id = uuid4()
    payload = TimelineEventCreate(
        patient_id=patient_id,
        event_time=utc_now(),
        event_type="DocumentUploaded",
        title="Lab report uploaded",
        source_module="documents",
        source_type="document",
        source_id=source_id,
        data_category=DataCategory.DOCUMENTS,
        verification_status=VerificationStatus.PATIENT_CONFIRMED,
    )
    first = svc.record_timeline_event(payload)
    second = svc.record_timeline_event(payload)
    assert first.id == second.id

    rows = db_session.execute(
        select(TimelineEvent).where(TimelineEvent.source_id == source_id)
    ).scalars().all()
    assert len(rows) == 1

    # Promote confirmed fact via FactConfirmed event idempotently
    fact_id = uuid4()
    doc_id = uuid4()
    with use_patient_core_event_session(db_session):
        event = DomainEvent(
            event_name="FactConfirmed",
            producer_module="documents",
            actor_user_id=patient_user.id,
            actor_role=ActorRole.PATIENT,
            patient_id=patient_id,
            payload={
                "fact_id": str(fact_id),
                "document_id": str(doc_id),
                "fact_category": "allergies",
                "field_path": "allergies[0]",
                "reviewer_user_id": str(patient_user.id),
                "reviewer_role": ActorRole.PATIENT.value,
                "verification_status": VerificationStatus.PATIENT_CONFIRMED.value,
                "effective_value_json": {
                    "substance": "Penicillin",
                    "reaction": "Urticaria",
                    "severity": "severe",
                },
                "source_reference": {
                    "document_id": str(doc_id),
                    "page_number": 1,
                    "section": "Allergies",
                    "text_span": "Allergic to Penicillin",
                },
            },
        )
        bus.publish(event)
        # Re-promote directly to test idempotency
        promoted_again = svc.promote_confirmed_fact(
            ConfirmedFactPromotionInput(
                fact_id=fact_id,
                document_id=doc_id,
                patient_id=patient_id,
                fact_category="allergies",
                field_path="allergies[0]",
                effective_value_json={"substance": "Penicillin", "severity": "severe"},
                verification_status=VerificationStatus.PATIENT_CONFIRMED,
                reviewer_user_id=patient_user.id,
                reviewer_role=ActorRole.PATIENT,
                source_reference=SourceReferenceDTO(document_id=doc_id, page_number=1),
            )
        )
        assert promoted_again is False

    allergies = svc.list_allergies(patient_id)
    assert len(allergies) == 1
    assert allergies[0].substance == "Penicillin"
    assert allergies[0].provenance.source_reference is not None
    assert allergies[0].provenance.source_reference.document_id == doc_id
    assert svc.get_severe_allergy_substances(patient_id) == ["Penicillin"]


def test_confirmed_allergy_never_gets_a_severity_nobody_stated(
    pc_client: TestClient,
    db_session: Session,
) -> None:
    user = create_user(db_session, email="sev.unknown@waselcare.test", display_name="Sev Unknown")
    headers = make_headers(user.id, role=ActorRole.PATIENT)
    patient_id = UUID(
        pc_client.post(
            "/api/v1/patients",
            json={"first_name": "Sev", "last_name": "Unknown"},
            headers=headers,
        ).json()["patient"]["id"]
    )
    svc = PatientCoreService(
        db_session, audit_service=AuditService(db_session), event_bus=get_event_bus()
    )
    for value in ({"substance": "Aspirin"}, {"substance": "Latex", "severity": "Severe"}):
        svc.promote_confirmed_fact(
            ConfirmedFactPromotionInput(
                fact_id=uuid4(),
                document_id=uuid4(),
                patient_id=patient_id,
                fact_category="allergies",
                field_path="allergies[].substance",
                effective_value_json=value,
                verification_status=VerificationStatus.PATIENT_CONFIRMED,
                reviewer_user_id=user.id,
                reviewer_role=ActorRole.PATIENT,
            )
        )
    added = pc_client.post(
        f"/api/v1/patients/{patient_id}/allergies", json={"substance": "Pollen"}, headers=headers
    )
    assert added.json()["severity"] == "unknown"
    assert {a.substance: a.severity for a in svc.list_allergies(patient_id)} == {
        "Aspirin": "unknown",
        "Latex": "severe",
        "Pollen": "unknown",
    }
