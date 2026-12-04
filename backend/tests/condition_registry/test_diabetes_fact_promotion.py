"""FactConfirmed -> diabetes promotion tests (synthetic data only, AGENTS.md rule 5)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.events.bus import InProcessEventBus
from app.events.schemas import DomainEvent
from app.modules.audit.models import AuditEvent
from app.modules.condition_registry.models import ConditionCase
from app.modules.diabetes.events import register_diabetes_event_handlers
from app.modules.diabetes.models import DiabetesCase, GlucoseReading, HbA1cRecord
from app.shared.enums import ActorRole
from app.shared.ids import new_uuid


def _setup(db_session: Session, *, status: str = "active") -> tuple[InProcessEventBus, UUID, UUID]:
    patient_id = new_uuid()
    case = ConditionCase(
        patient_id=patient_id,
        module_type="diabetes",
        status=status,
        created_by_user_id=patient_id,
    )
    db_session.add(case)
    db_session.commit()
    bus = InProcessEventBus()
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    register_diabetes_event_handlers(bus, session_factory=factory)
    return bus, patient_id, case.id


def _fact(
    patient_id: UUID,
    value: dict[str, object],
    *,
    category: str = "observations",
    fact_id: UUID | None = None,
    document_id: UUID | None = None,
) -> DomainEvent:
    return DomainEvent(
        event_name="FactConfirmed",
        producer_module="documents",
        actor_user_id=patient_id,
        actor_role=ActorRole.PATIENT,
        patient_id=patient_id,
        payload={
            "fact_id": str(fact_id or new_uuid()),
            "document_id": str(document_id or new_uuid()),
            "fact_category": category,
            "field_path": "observations[]",
            "effective_value_json": value,
            "verification_status": "patient_confirmed",
            "reviewer_user_id": str(patient_id),
            "reviewer_role": "patient",
        },
    )


def test_hba1c_promoted_idempotently_with_provenance(db_session: Session) -> None:
    bus, patient_id, case_id = _setup(db_session)
    fact_id, doc_id = new_uuid(), new_uuid()
    value = {"label": "HbA1c", "code": "hba1c", "value_numeric": 7.2, "unit": "%",
             "effective_at": "2026-11-20T08:00:00+00:00"}
    captured: list[DomainEvent] = []
    bus.subscribe("ConditionMeasurementRecorded", "capture", captured.append)

    bus.publish(_fact(patient_id, value, fact_id=fact_id, document_id=doc_id))
    bus.publish(_fact(patient_id, value, fact_id=fact_id, document_id=doc_id))

    rows = db_session.execute(select(HbA1cRecord)).scalars().all()
    assert len(rows) == 1
    assert rows[0].condition_case_id == case_id
    assert rows[0].value_percent == 7.2
    assert rows[0].source_document_id == doc_id
    assert rows[0].observation_id == fact_id
    assert rows[0].test_date.isoformat() == "2026-11-20"
    assert rows[0].verification_status == "patient_confirmed"
    assert [e.payload["record_type"] for e in captured] == ["hba1c_record"]
    audits = db_session.execute(
        select(AuditEvent).where(AuditEvent.action == "diabetes.fact_promoted")
    ).scalars().all()
    assert len(audits) == 1


def test_glucose_mmol_converted_and_not_duplicated_without_date(db_session: Session) -> None:
    bus, patient_id, _ = _setup(db_session)
    doc_id = new_uuid()
    value = {"label": "Fasting Glucose", "value_numeric": 7.0, "unit": "mmol/L"}

    bus.publish(_fact(patient_id, value, document_id=doc_id))
    bus.publish(_fact(patient_id, value, document_id=doc_id))  # re-confirm, new event time

    rows = db_session.execute(select(GlucoseReading)).scalars().all()
    assert len(rows) == 1
    assert rows[0].value_mg_dl == round(7.0 * 18.0182, 2)
    assert rows[0].original_value == 7.0
    assert rows[0].original_unit == "mmol/L"
    assert rows[0].context == "fasting"
    assert rows[0].source_device is not None
    assert rows[0].source_device.startswith("Document extraction")


def test_glycemia_label_and_out_of_range_value(db_session: Session) -> None:
    bus, patient_id, _ = _setup(db_session)
    bus.publish(_fact(patient_id, {"label": "Glycemia", "value_numeric": 110, "unit": "mg/dL"}))
    bus.publish(_fact(patient_id, {"label": "Blood glucose", "value_numeric": 99999,
                                   "unit": "mg/dL"}))  # rejected, must not raise
    rows = db_session.execute(select(GlucoseReading)).scalars().all()
    assert [r.value_mg_dl for r in rows] == [110.0]


def test_diabetes_condition_sets_type_but_leaves_targets_pending(db_session: Session) -> None:
    bus, patient_id, case_id = _setup(db_session)
    bus.publish(_fact(patient_id, {"label": "Type 2 diabetes mellitus"},
                      category="general_conditions"))
    profile = db_session.get(DiabetesCase, case_id)
    assert profile is not None
    assert profile.diabetes_type == "type_2"
    assert profile.target_fasting_min is None
    assert profile.target_fasting_max is None


def test_no_promotion_without_active_diabetes_case(db_session: Session) -> None:
    bus, patient_id, _ = _setup(db_session, status="closed")
    bus.publish(_fact(patient_id, {"label": "HbA1c", "value_numeric": 6.5}))
    bus.publish(_fact(patient_id, {"label": "Glucose", "value_numeric": 100, "unit": "mg/dL"}))
    assert db_session.execute(select(HbA1cRecord)).first() is None
    assert db_session.execute(select(GlucoseReading)).first() is None
