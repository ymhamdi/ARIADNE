"""RBAC & least-privilege tests for `medication` and `pharmacy` endpoints."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.shared.enums import AccessPurpose, ActorRole, DataCategory, OrganizationType
from app.shared.errors import ErrorCode
from tests.patient_core.conftest import (
    add_care_team,
    create_org_and_membership,
    create_user,
    make_headers,
)


def test_medication_rbac_and_pharmacy_least_privilege(
    med_client: TestClient,
    db_session: Session,
) -> None:
    patient_user = create_user(db_session, email="med.p1@waselcare.test", display_name="Patient")
    clinician = create_user(db_session, email="med.dr@waselcare.test", display_name="Clinician")
    pharmacist = create_user(db_session, email="med.ph@waselcare.test", display_name="Pharmacist")

    clinic = create_org_and_membership(
        db_session,
        user_id=clinician.id,
        role=ActorRole.CLINICIAN,
        org_type=OrganizationType.CLINIC,
    )
    pharmacy = create_org_and_membership(
        db_session,
        user_id=pharmacist.id,
        role=ActorRole.PHARMACIST,
        org_name="Pharmacie Atlas",
        org_type=OrganizationType.PHARMACY,
    )

    p_headers = make_headers(user_id=patient_user.id, role=ActorRole.PATIENT)
    dr_headers = make_headers(user_id=clinician.id, role=ActorRole.CLINICIAN, org_id=clinic.id)
    ph_headers = make_headers(user_id=pharmacist.id, role=ActorRole.PHARMACIST, org_id=pharmacy.id)

    p_resp = med_client.post(
        "/api/v1/patients",
        json={"first_name": "Nour", "last_name": "Zidi"},
        headers=p_headers,
    )
    patient_id = p_resp.json()["patient"]["id"]

    # 1. Patient CANNOT issue/sign a prescription -> 403 ACCESS_DENIED_ROLE
    p_rx = med_client.post(
        f"/api/v1/patients/{patient_id}/prescriptions",
        json={
            "lines": [
                {"drug_name": "Amoxicillin", "dose_text": "500 mg", "prescribed_quantity": 20}
            ]
        },
        headers=p_headers,
    )
    assert p_rx.status_code == 403
    assert p_rx.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value

    # 2. Pharmacist CANNOT read patient medication statements or prescriptions -> 403
    ph_meds = med_client.get(f"/api/v1/patients/{patient_id}/medications", headers=ph_headers)
    assert ph_meds.status_code == 403
    assert ph_meds.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_SCOPE.value

    ph_rx = med_client.get(f"/api/v1/patients/{patient_id}/prescriptions", headers=ph_headers)
    assert ph_rx.status_code == 403
    assert ph_rx.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_SCOPE.value

    # 3. Clinician on care team issues Rx, then patient/clinician CANNOT call pharmacy verify
    add_care_team(
        db_session,
        patient_id=UUID(patient_id),
        clinician_user_id=clinician.id,
        organization_id=clinic.id,
        allowed_categories=[DataCategory.MEDICATIONS, DataCategory.PRESCRIPTIONS],
    )
    rx = med_client.post(
        f"/api/v1/patients/{patient_id}/prescriptions",
        json={
            "lines": [
                {"drug_name": "Amoxicillin", "dose_text": "500 mg", "prescribed_quantity": 20}
            ]
        },
        headers=dr_headers,
    )
    assert rx.status_code == 201
    rx_id = rx.json()["prescription"]["id"]
    code = rx.json()["verification_code"]

    dr_verify = med_client.post(
        "/api/v1/pharmacy/prescriptions/verify",
        json={"prescription_id": rx_id, "verification_code": code},
        headers=dr_headers,
    )
    assert dr_verify.status_code == 403
    assert dr_verify.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value

    # 4. PharmacyPrescriptionDTO field-leak check
    ok = med_client.post(
        "/api/v1/pharmacy/prescriptions/verify",
        json={"prescription_id": rx_id, "verification_code": code},
        headers={**ph_headers, "X-Access-Purpose": AccessPurpose.DISPENSING.value},
    )
    assert ok.status_code == 200
    payload = ok.json()
    expected_keys = {
        "prescription_id",
        "status",
        "issued_at",
        "valid_until",
        "prescriber_name",
        "organization_name",
        "patient_initials",
        "severe_drug_allergy_warnings",
        "lines",
    }
    assert set(payload.keys()) == expected_keys
    assert "patient_id" not in payload
    assert "conditions" not in payload
    assert "notes" not in payload
