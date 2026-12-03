"""Simultaneous dispenses of one prescription never exceed the prescribed quantity."""

import os
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.db import get_db
from app.modules.medication.models import PrescriptionLine
from app.shared.enums import ActorRole, DataCategory, OrganizationType
from tests.patient_core.conftest import (
    add_care_team,
    create_org_and_membership,
    create_user,
    make_headers,
)

ATTEMPTS = 6

pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL", "").startswith("postgresql"),
    reason="row locks need PostgreSQL: set TEST_DATABASE_URL",
)


def test_parallel_dispenses_stop_at_the_prescribed_quantity(
    med_client: TestClient, db_session: Session
) -> None:
    doctor = create_user(db_session, email="lock.doc@example.test", display_name="Dr Lock")
    clinic = create_org_and_membership(
        db_session,
        user_id=doctor.id,
        role=ActorRole.CLINICIAN,
        org_name="Lock Clinic",
        org_type=OrganizationType.CLINIC,
    )
    pharmacist = create_user(db_session, email="lock.ph@example.test", display_name="Ph Lock")
    pharmacy = create_org_and_membership(
        db_session,
        user_id=pharmacist.id,
        role=ActorRole.PHARMACIST,
        org_name="Lock Pharmacy",
        org_type=OrganizationType.PHARMACY,
    )
    patient = create_user(db_session, email="lock.pat@example.test", display_name="Pat Lock")
    patient_id = med_client.post(
        "/api/v1/patients",
        json={"first_name": "Pat", "last_name": "Lock"},
        headers=make_headers(user_id=patient.id, role=ActorRole.PATIENT),
    ).json()["patient"]["id"]
    add_care_team(
        db_session,
        patient_id=UUID(patient_id),
        clinician_user_id=doctor.id,
        organization_id=clinic.id,
        allowed_categories=[DataCategory.PRESCRIPTIONS, DataCategory.MEDICATIONS],
    )
    issued = med_client.post(
        f"/api/v1/patients/{patient_id}/prescriptions",
        json={
            "lines": [{"drug_name": "Amlodipine", "dose_text": "5 mg", "prescribed_quantity": 20}]
        },
        headers=make_headers(user_id=doctor.id, role=ActorRole.CLINICIAN, org_id=clinic.id),
    )
    assert issued.status_code == 201, issued.text
    prescription = issued.json()["prescription"]
    line_id = prescription["lines"][0]["id"]
    url = f"/api/v1/prescriptions/{prescription['id']}/dispense-events"
    headers = make_headers(user_id=pharmacist.id, role=ActorRole.PHARMACIST, org_id=pharmacy.id)

    # One database session per request, as in production.
    sessions = sessionmaker(bind=db_session.get_bind(), autoflush=False, expire_on_commit=False)

    def own_session() -> Generator[Session, None, None]:
        with sessions() as session:
            yield session

    app = med_client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[get_db] = own_session

    def dispense(_: int) -> int:
        return med_client.post(
            url,
            headers=headers,
            json={
                "verification_code": issued.json()["verification_code"],
                "prescription_line_id": line_id,
                "dispensed_quantity": 20,
                "idempotency_key": uuid4().hex,
            },
        ).status_code

    with ThreadPoolExecutor(ATTEMPTS) as pool:
        codes = sorted(pool.map(dispense, range(ATTEMPTS)))

    assert codes == [201] + [400] * (ATTEMPTS - 1)
    db_session.expire_all()
    total = db_session.execute(
        select(PrescriptionLine.dispensed_quantity_total).where(
            PrescriptionLine.id == UUID(line_id)
        )
    ).scalar_one()
    assert total == 20
