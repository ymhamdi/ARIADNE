"""Contract conformance tests for `PatientCoreServiceProtocol`."""

from uuid import uuid4

from sqlalchemy.orm import Session

from app.events.bus import InProcessEventBus
from app.modules.audit.service import AuditService
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.modules.patient_core.schemas import (
    ConfirmedFactPromotionInput,
    PatientCreateRequest,
    TimelineEventCreate,
)
from app.modules.patient_core.service import PatientCoreService
from app.shared.enums import AccessPurpose, ActorRole, DataCategory, VerificationStatus
from app.shared.schemas import ActorContext
from app.shared.time import utc_now
from tests.patient_core.conftest import create_user


def test_patient_core_service_satisfies_protocol(db_session: Session) -> None:
    bus = InProcessEventBus()
    service: PatientCoreServiceProtocol = PatientCoreService(
        db_session,
        audit_service=AuditService(db_session),
        event_bus=bus,
    )
    user = create_user(db_session, email="contract.pc@waselcare.test", display_name="Contract User")
    actor = ActorContext(
        user_id=user.id,
        active_role=ActorRole.PATIENT,
        purpose=AccessPurpose.SELF_MANAGEMENT,
        request_id="req_contract_pc",
    )

    created = service.create_patient(
        PatientCreateRequest(first_name="Sonia", last_name="Ben Amor"),
        actor=actor,
    )
    pid = created.patient.id

    assert service.patient_exists(pid) is True
    assert service.get_patient_owner_user_id(pid) == user.id
    assert service.get_patient_initials(pid) == "S. B."
    assert service.get_severe_allergy_substances(pid) == []

    summary = service.get_patient_summary(pid, {DataCategory.PROFILE})
    assert summary.patient.id == pid
    assert summary.profile is not None

    tl_event = service.record_timeline_event(
        TimelineEventCreate(
            patient_id=pid,
            event_time=utc_now(),
            event_type="ConditionMeasurementRecorded",
            title="HbA1c recorded",
            source_module="diabetes",
            source_type="hba1c",
            source_id=uuid4(),
            data_category=DataCategory.DIABETES,
            verification_status=VerificationStatus.CLINICIAN_VERIFIED,
        )
    )
    assert tl_event.patient_id == pid

    page = service.get_timeline(pid, {DataCategory.DIABETES})
    assert page.total == 1

    promoted = service.promote_confirmed_fact(
        ConfirmedFactPromotionInput(
            fact_id=uuid4(),
            document_id=uuid4(),
            patient_id=pid,
            fact_category="observations",
            field_path="observations[0]",
            effective_value_json={
                "code": "BP_SYS",
                "label": "Systolic BP",
                "value_numeric": 120.0,
                "unit": "mmHg",
            },
            verification_status=VerificationStatus.PATIENT_CONFIRMED,
            reviewer_user_id=user.id,
            reviewer_role=ActorRole.PATIENT,
        )
    )
    assert promoted is True
