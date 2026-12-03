"""Event contract, multi-condition timeline coexistence, and DiabetesServiceProtocol tests."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.events.bus import InProcessEventBus
from app.events.schemas import DomainEvent
from app.modules.audit.service import AuditService
from app.modules.diabetes.enums import DiabetesType, GlucoseContext, GlucoseUnit
from app.modules.diabetes.interfaces import DiabetesServiceProtocol
from app.modules.diabetes.mocks import MockConditionRegistryService
from app.modules.diabetes.schemas import (
    DiabetesFollowUpCreate,
    DiabetesProfileUpdate,
    GlucoseReadingCreate,
    HbA1cRecordCreate,
)
from app.modules.diabetes.service import (
    EVENT_CONDITION_MEASUREMENT_RECORDED,
    DiabetesService,
)
from app.modules.diabetes.tests.conftest import World
from app.modules.organizations.service import OrganizationService
from app.modules.patient_core.events import (
    register_patient_core_event_handlers,
    use_patient_core_event_session,
)
from app.modules.patient_core.schemas import PatientCreateRequest
from app.modules.patient_core.service import PatientCoreService
from app.security.policy import PolicyEngine
from app.shared.enums import ActorRole, DataCategory
from app.shared.ids import new_uuid
from app.shared.time import utc_now

CONTRACT_PAYLOAD_KEYS = {
    "condition_case_id",
    "module_type",
    "record_type",
    "record_id",
    "effective_at",
    "verification_status",
}


def test_diabetes_events_carry_no_phi_and_conform_to_contract(
    client: TestClient, world: World, captured_events: list[DomainEvent]
) -> None:
    client.patch(
        world.url("profile"),
        headers=world.endo.headers,
        json={"diabetes_type": "type_2", "target_fasting_min": 80, "target_fasting_max": 130},
    )
    assert captured_events == []  # profile edits do not emit measurement events

    glu = client.post(
        world.url("glucose-readings"),
        headers=world.patient.headers,
        json={"value": 115.0, "unit": "mg/dL", "context": "fasting"},
    )
    sym = client.post(
        world.url("symptoms"),
        headers=world.patient.headers,
        json={
            "symptom_name": "Secret blurred vision",
            "severity_grade": 3,
            "patient_note": "Private PHI text",
        },
    )
    assert glu.status_code == 201
    assert sym.status_code == 201
    assert [e.payload["record_type"] for e in captured_events] == [
        "glucose_reading",
        "diabetes_symptom_report",
    ]

    for event in captured_events:
        assert event.event_name == EVENT_CONDITION_MEASUREMENT_RECORDED
        assert event.producer_module == "diabetes"
        assert event.patient_id == world.patient.user_id
        assert CONTRACT_PAYLOAD_KEYS <= set(event.payload)
        assert event.payload["condition_case_id"] == str(world.case_id)
        assert event.payload["module_type"] == "diabetes"
        assert event.payload["data_category"] == "diabetes"
        serialized = event.model_dump_json()
        assert "Secret blurred vision" not in serialized
        assert "Private PHI text" not in serialized


def test_diabetes_and_cancer_events_coexist_on_patient_core_timeline(
    db_session: Session,
    world: World,
) -> None:
    """Verify Diabetes events project onto Patient Core's unified timeline alongside Cancer."""
    bus = InProcessEventBus()
    register_patient_core_event_handlers(bus)

    audit = AuditService(db_session)
    org_service = OrganizationService(db_session)
    patient_core = PatientCoreService(
        db_session,
        audit_service=audit,
        event_bus=bus,
        org_service=org_service,
    )

    with use_patient_core_event_session(db_session):
        created = patient_core.create_patient(
            PatientCreateRequest(first_name="Sarah", last_name="Synthetic"),
            actor=world.patient.context(),
        )
        patient_id = created.patient.id
        mock_reg = MockConditionRegistryService()
        mock_reg.register_case(case_id=world.case_id, patient_id=patient_id)

        policy = PolicyEngine(
            db_session,
            org_service=org_service,
            audit_service=audit,
            patient_owner_resolver=lambda pid: patient_core.get_patient_owner_user_id(pid),
        )
        diabetes_svc = DiabetesService(
            db_session,
            registry=mock_reg,
            patient_core=patient_core,
            policy=policy,
            audit=audit,
            event_bus=bus,
        )

        reading = diabetes_svc.create_glucose_reading(
            world.case_id,
            GlucoseReadingCreate(
                value=118.0, unit=GlucoseUnit.MG_DL, context=GlucoseContext.FASTING
            ),
            actor=world.patient.context(),
        )

        # Simulate a Cancer module measurement event for the same patient.
        cancer_record_id = new_uuid()
        bus.publish(
            DomainEvent(
                event_name=EVENT_CONDITION_MEASUREMENT_RECORDED,
                producer_module="cancer",
                actor_user_id=world.patient.user_id,
                actor_role=ActorRole.PATIENT,
                patient_id=patient_id,
                correlation_id="req_cancer_sim",
                payload={
                    "condition_case_id": str(world.cancer_case_id),
                    "module_type": "cancer",
                    "data_category": "cancer",
                    "record_type": "symptom_report",
                    "record_id": str(cancer_record_id),
                    "effective_at": (utc_now() + timedelta(minutes=1)).isoformat(),
                    "verification_status": "self_reported",
                },
            )
        )

        all_timeline = patient_core.get_timeline(
            patient_id,
            {DataCategory.DIABETES, DataCategory.CANCER},
        )
        source_ids = {item.source_id for item in all_timeline.items}
        assert reading.id in source_ids
        assert cancer_record_id in source_ids

        diabetes_only = patient_core.get_timeline(
            patient_id,
            {DataCategory.DIABETES},
            category=DataCategory.DIABETES,
        )
        assert [item.source_id for item in diabetes_only.items] == [reading.id]
        assert diabetes_only.items[0].condition_case_id == world.case_id


def test_diabetes_service_protocol_implementation(service: DiabetesService, world: World) -> None:
    assert isinstance(service, DiabetesServiceProtocol)

    service.upsert_profile(
        world.case_id,
        DiabetesProfileUpdate(
            diabetes_type=DiabetesType.TYPE_1,
            target_fasting_min=75.0,
            target_fasting_max=125.0,
            frequency_instructions="Fasting and pre-meal readings.",
        ),
        actor=world.endo.context(),
    )
    service.create_glucose_reading(
        world.case_id,
        GlucoseReadingCreate(value=6.2, unit=GlucoseUnit.MMOL_L, context=GlucoseContext.FASTING),
        actor=world.patient.context(),
    )
    service.create_hba1c_record(
        world.case_id,
        HbA1cRecordCreate(value_percent=6.9, test_date=utc_now().date()),
        actor=world.endo.context(),
    )
    service.create_follow_up(
        world.case_id,
        DiabetesFollowUpCreate(due_date=utc_now().date(), outstanding_test="Lipid panel"),
        actor=world.endo.context(),
    )

    summary = service.get_case_summary(world.case_id)
    assert summary.profile_status == "recorded"
    assert summary.trends_14d.reading_count == 1
    assert summary.trends_14d.in_range_count == 1
    assert summary.latest_hba1c is not None
    assert summary.latest_hba1c.value_percent == 6.9
    assert summary.pending_follow_ups == 1

    trends_30 = service.compute_glucose_trends(world.case_id, days=30)
    assert trends_30.window_days == 30
    assert trends_30.reading_count == 1
