"""Unit and workflow tests for `medication` statements, links, Rx, and dispensing."""

from datetime import timedelta
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.events.bus import get_event_bus
from app.events.schemas import DomainEvent
from app.modules.medication.models import (
    MedicationReviewFlag,
    MedicationStatement,
    Prescription,
)
from app.shared.enums import (
    ActorRole,
    DataCategory,
    OrganizationType,
    PrescriptionStatus,
    VerificationStatus,
)
from app.shared.errors import ErrorCode
from app.shared.time import utc_now
from tests.patient_core.conftest import (
    add_care_team,
    create_org_and_membership,
    create_user,
    make_headers,
)


def test_multi_condition_case_links_and_duplicate_therapy_flag(
    med_client: TestClient,
    db_session: Session,
) -> None:
    patient_user = create_user(
        db_session, email="med.links@waselcare.test", display_name="Amira Gharbi"
    )
    headers = make_headers(user_id=patient_user.id, role=ActorRole.PATIENT)
    p_resp = med_client.post(
        "/api/v1/patients",
        json={"first_name": "Amira", "last_name": "Gharbi"},
        headers=headers,
    )
    assert p_resp.status_code == 201
    patient_id = p_resp.json()["patient"]["id"]

    case_diabetes = str(uuid4())
    case_cancer = str(uuid4())

    # Single MedicationStatement linked to case 1
    m1 = med_client.post(
        f"/api/v1/patients/{patient_id}/medications",
        json={
            "drug_name": "Metformin",
            "dose_text": "850 mg",
            "frequency": "twice daily",
            "condition_case_ids": [case_diabetes],
        },
        headers=headers,
    )
    assert m1.status_code == 201
    med_id = m1.json()["id"]

    # Link same MedicationStatement to case 2 without duplicating MedicationStatement row
    linked = med_client.post(
        f"/api/v1/medications/{med_id}/case-links",
        json={"condition_case_id": case_cancer, "indication_note": "Steroid hyperglycemia"},
        headers=headers,
    )
    assert linked.status_code == 200
    assert len(linked.json()["case_links"]) == 2
    assert db_session.query(MedicationStatement).count() == 1

    # Adding a second active Metformin triggers non-diagnostic MedicationReviewFlag
    m2 = med_client.post(
        f"/api/v1/patients/{patient_id}/medications",
        json={"drug_name": "metformin", "dose_text": "500 mg"},
        headers=headers,
    )
    assert m2.status_code == 201
    flags = db_session.execute(select(MedicationReviewFlag)).scalars().all()
    assert len(flags) == 1
    assert flags[0].flag_type == "potential_duplicate_therapy"


def test_prescription_verify_partial_full_and_over_dispense_flow(
    med_client: TestClient,
    db_session: Session,
) -> None:
    patient_user = create_user(db_session, email="rx.p@waselcare.test", display_name="Sami Ben Ali")
    clinician = create_user(db_session, email="rx.dr@waselcare.test", display_name="Dr. Trabelsi")
    pharmacist = create_user(db_session, email="rx.ph@waselcare.test", display_name="Ph. Haddad")

    clinic = create_org_and_membership(
        db_session,
        user_id=clinician.id,
        role=ActorRole.CLINICIAN,
        org_name="Clinique Espoir",
        org_type=OrganizationType.CLINIC,
    )
    pharmacy = create_org_and_membership(
        db_session,
        user_id=pharmacist.id,
        role=ActorRole.PHARMACIST,
        org_name="Pharmacie El Menzah",
        org_type=OrganizationType.PHARMACY,
    )

    p_headers = make_headers(user_id=patient_user.id, role=ActorRole.PATIENT)
    dr_headers = make_headers(user_id=clinician.id, role=ActorRole.CLINICIAN, org_id=clinic.id)
    ph_headers = make_headers(user_id=pharmacist.id, role=ActorRole.PHARMACIST, org_id=pharmacy.id)

    p_resp = med_client.post(
        "/api/v1/patients",
        json={"first_name": "Sami", "last_name": "Ben Ali"},
        headers=p_headers,
    )
    patient_id = p_resp.json()["patient"]["id"]

    # Record a severe allergy so PharmacyPrescriptionDTO surfaces only severe allergy warning
    al_resp = med_client.post(
        f"/api/v1/patients/{patient_id}/allergies",
        json={"substance": "Penicillin", "severity": "severe", "reaction": "Anaphylaxis"},
        headers=p_headers,
    )
    assert al_resp.status_code == 201

    add_care_team(
        db_session,
        patient_id=UUID(patient_id),
        clinician_user_id=clinician.id,
        organization_id=clinic.id,
        allowed_categories=[DataCategory.MEDICATIONS, DataCategory.PRESCRIPTIONS],
    )

    # Clinician issues signed prescription for 90 tablets
    rx_resp = med_client.post(
        f"/api/v1/patients/{patient_id}/prescriptions",
        json={
            "prescriber_name": "Dr. Trabelsi",
            "organization_name": "Clinique Espoir",
            "lines": [
                {
                    "drug_name": "Metformin",
                    "dose_text": "850 mg",
                    "frequency": "TID",
                    "prescribed_quantity": 90,
                }
            ],
        },
        headers=dr_headers,
    )
    assert rx_resp.status_code == 201
    rx_data = rx_resp.json()
    rx_id = rx_data["prescription"]["id"]
    line_id = rx_data["prescription"]["lines"][0]["id"]
    code = rx_data["verification_code"]
    assert rx_data["prescription"]["status"] == PrescriptionStatus.SIGNED.value

    # Wrong verification code -> 403
    bad_verify = med_client.post(
        "/api/v1/pharmacy/prescriptions/verify",
        json={"prescription_id": rx_id, "verification_code": "wrong-code-123"},
        headers=ph_headers,
    )
    assert bad_verify.status_code == 403

    # Valid verification returns least-privilege PharmacyPrescriptionDTO
    ok_verify = med_client.post(
        "/api/v1/pharmacy/prescriptions/verify",
        json={"prescription_id": rx_id, "verification_code": code},
        headers=ph_headers,
    )
    assert ok_verify.status_code == 200
    v_body = ok_verify.json()
    assert v_body["patient_initials"] == "S. B."
    assert v_body["severe_drug_allergy_warnings"] == ["Penicillin"]
    assert v_body["lines"][0]["remaining_quantity"] == 90

    # Partial dispense 30/90 -> partially_dispensed
    d1 = med_client.post(
        f"/api/v1/prescriptions/{rx_id}/dispense-events",
        json={
            "verification_code": code,
            "prescription_line_id": line_id,
            "dispensed_quantity": 30,
            "idempotency_key": "disp-1",
        },
        headers=ph_headers,
    )
    assert d1.status_code == 201
    assert d1.json()["dispense_type"] == "partial"

    # Duplicate idempotency key -> 409 DUPLICATE_RESOURCE
    dup = med_client.post(
        f"/api/v1/prescriptions/{rx_id}/dispense-events",
        json={
            "verification_code": code,
            "prescription_line_id": line_id,
            "dispensed_quantity": 10,
            "idempotency_key": "disp-1",
        },
        headers=ph_headers,
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == ErrorCode.DUPLICATE_RESOURCE.value

    # Over-dispense 61/60 remaining -> 400 VALIDATION_ERROR
    over = med_client.post(
        f"/api/v1/prescriptions/{rx_id}/dispense-events",
        json={
            "verification_code": code,
            "prescription_line_id": line_id,
            "dispensed_quantity": 61,
        },
        headers=ph_headers,
    )
    assert over.status_code == 400
    assert over.json()["error"]["code"] == ErrorCode.VALIDATION_ERROR.value

    # Full remaining dispense 60/90 -> dispensed
    d2 = med_client.post(
        f"/api/v1/prescriptions/{rx_id}/dispense-events",
        json={
            "verification_code": code,
            "prescription_line_id": line_id,
            "dispensed_quantity": 60,
        },
        headers=ph_headers,
    )
    assert d2.status_code == 201
    assert d2.json()["dispense_type"] == "full"

    rx_list = med_client.get(f"/api/v1/patients/{patient_id}/prescriptions", headers=p_headers)
    assert rx_list.status_code == 200
    assert rx_list.json()[0]["status"] == PrescriptionStatus.DISPENSED.value
    assert rx_list.json()[0]["lines"][0]["remaining_quantity"] == 0

    # Timeline contains PrescriptionIssued and MedicationDispensed
    tl = med_client.get(f"/api/v1/patients/{patient_id}/timeline", headers=p_headers)
    assert tl.status_code == 200
    ev_types = {item["event_type"] for item in tl.json()["items"]}
    assert {"PrescriptionIssued", "MedicationDispensed"}.issubset(ev_types)

    # Expired prescription cannot be dispensed -> 400 INVALID_STATE_TRANSITION
    db_rx = db_session.get(Prescription, UUID(d1.json()["prescription_line_id"]))
    assert db_rx is None  # sanity check
    rx_row = db_session.execute(select(Prescription)).scalar_one()
    rx_row.valid_until = utc_now() - timedelta(days=1)
    db_session.commit()
    expired = med_client.post(
        "/api/v1/pharmacy/prescriptions/verify",
        json={"prescription_id": rx_id, "verification_code": code},
        headers=ph_headers,
    )
    assert expired.status_code == 400
    assert expired.json()["error"]["code"] == ErrorCode.INVALID_STATE_TRANSITION.value


def test_fact_confirmed_promotes_medication_idempotently(
    med_client: TestClient,
    db_session: Session,
) -> None:
    patient_user = create_user(
        db_session,
        email="med.fact@waselcare.test",
        display_name="Fact User",
    )
    p_headers = make_headers(user_id=patient_user.id, role=ActorRole.PATIENT)
    p_resp = med_client.post(
        "/api/v1/patients",
        json={"first_name": "Fact", "last_name": "User"},
        headers=p_headers,
    )
    patient_id = p_resp.json()["patient"]["id"]

    bus = get_event_bus()
    fact_id = uuid4()
    doc_id = uuid4()
    for _ in range(2):
        bus.publish(
            DomainEvent(
                event_name="FactConfirmed",
                producer_module="documents",
                actor_user_id=patient_user.id,
                actor_role=ActorRole.PATIENT,
                patient_id=UUID(patient_id),
                payload={
                    "fact_id": str(fact_id),
                    "document_id": str(doc_id),
                    "fact_category": "medications",
                    "effective_value_json": {
                        "drug_name": "Atorvastatin",
                        "dose_text": "20 mg",
                        "frequency": "once daily",
                    },
                    "verification_status": VerificationStatus.PATIENT_CONFIRMED.value,
                    "reviewer_user_id": str(patient_user.id),
                    "reviewer_role": ActorRole.PATIENT.value,
                },
            )
        )

    meds = med_client.get(f"/api/v1/patients/{patient_id}/medications", headers=p_headers)
    assert meds.status_code == 200
    assert len(meds.json()) == 1
    assert meds.json()[0]["drug_name"] == "Atorvastatin"
    assert meds.json()[0]["provenance"]["verification_status"] == "patient_confirmed"
