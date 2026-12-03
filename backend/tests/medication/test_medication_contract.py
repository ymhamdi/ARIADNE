"""Contract conformance tests for `MedicationServiceProtocol`."""

from uuid import uuid4

from sqlalchemy.orm import Session

from app.events.bus import InProcessEventBus
from app.modules.audit.service import AuditService
from app.modules.medication.interfaces import MedicationServiceProtocol
from app.modules.medication.schemas import (
    DispenseEventCreate,
    PrescriptionCreate,
    PrescriptionLineCreate,
)
from app.modules.medication.service import MedicationService
from app.shared.enums import AccessPurpose, ActorRole, OrganizationType
from app.shared.schemas import ActorContext
from tests.patient_core.conftest import create_org_and_membership, create_user


def test_medication_service_satisfies_protocol(db_session: Session) -> None:
    dr_user = create_user(db_session, email="med.c.dr@waselcare.test", display_name="Dr Contract")
    ph_user = create_user(db_session, email="med.c.ph@waselcare.test", display_name="Ph Contract")
    pharmacy = create_org_and_membership(
        db_session,
        user_id=ph_user.id,
        role=ActorRole.PHARMACIST,
        org_name="Contract Pharmacy",
        org_type=OrganizationType.PHARMACY,
    )

    service: MedicationServiceProtocol = MedicationService(
        db_session,
        audit_service=AuditService(db_session),
        event_bus=InProcessEventBus(),
    )

    dr_actor = ActorContext(
        user_id=dr_user.id,
        active_role=ActorRole.CLINICIAN,
        purpose=AccessPurpose.TREATMENT,
        request_id="req_med_contract_1",
    )
    ph_actor = ActorContext(
        user_id=ph_user.id,
        active_role=ActorRole.PHARMACIST,
        organization_id=pharmacy.id,
        purpose=AccessPurpose.DISPENSING,
        request_id="req_med_contract_2",
    )

    patient_id = uuid4()
    created = service.create_signed_prescription(
        patient_id,
        PrescriptionCreate(
            lines=[
                PrescriptionLineCreate(
                    drug_name="Insulin Glargine",
                    dose_text="10 units",
                    prescribed_quantity=30,
                )
            ]
        ),
        actor=dr_actor,
    )
    assert created.verification_code

    active_meds = service.list_active_medications(patient_id)
    assert len(active_meds) == 1

    verified = service.verify_prescription_for_pharmacy(
        created.prescription.id,
        created.verification_code,
        actor=ph_actor,
    )
    assert verified.prescription_id == created.prescription.id

    dispensed = service.record_dispense_event(
        created.prescription.id,
        DispenseEventCreate(
            verification_code=created.verification_code,
            prescription_line_id=created.prescription.lines[0].id,
            dispensed_quantity=30,
        ),
        actor=ph_actor,
    )
    assert dispensed.dispense_type == "full"
