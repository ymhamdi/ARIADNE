"""Patient-confirmed diagnoses open condition cases; diabetes/cancer backfill from Patient Core.

Synthetic data only (AGENTS.md rule 5).
"""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.events.bus import InProcessEventBus
from app.events.schemas import DomainEvent
from app.modules.cancer.events import register_cancer_event_handlers
from app.modules.cancer.models import CancerCase
from app.modules.condition_registry.events import register_condition_registry_event_handlers
from app.modules.condition_registry.models import ConditionCase
from app.modules.diabetes.events import register_diabetes_event_handlers
from app.modules.diabetes.models import DiabetesCase, GlucoseReading, HbA1cRecord
from app.modules.patient_core.events import register_patient_core_event_handlers
from app.modules.patient_core.models import TimelineEvent
from app.shared.enums import ActorRole
from app.shared.ids import new_uuid
from tests.helpers import auth_headers


def _patient(client: TestClient, email: str) -> tuple[UUID, UUID]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPass123!", "display_name": "Synthetic Pat"},
    ).json()
    headers = auth_headers(reg["access_token"], role=ActorRole.PATIENT)
    created = client.post(
        "/api/v1/patients",
        headers=headers,
        json={"first_name": "Synth", "last_name": "Patient", "preferred_language": "fr"},
    )
    assert created.status_code == 201, created.text
    return UUID(created.json()["patient"]["id"]), UUID(reg["user"]["id"])


def _bus(db_session: Session) -> InProcessEventBus:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    bus = InProcessEventBus()
    # Same order as app.main lifespan.
    register_patient_core_event_handlers(bus, session_factory=factory)
    register_condition_registry_event_handlers(bus, session_factory=factory)
    register_diabetes_event_handlers(bus, session_factory=factory)
    register_cancer_event_handlers(bus, session_factory=factory)
    return bus


def _confirm(
    patient_id: UUID,
    reviewer: UUID,
    category: str,
    value: dict[str, object],
    *,
    role: str = "patient",
    document_id: UUID | None = None,
) -> DomainEvent:
    return DomainEvent(
        event_name="FactConfirmed",
        producer_module="documents",
        actor_user_id=reviewer,
        actor_role=ActorRole(role),
        patient_id=patient_id,
        payload={
            "fact_id": str(new_uuid()),
            "document_id": str(document_id or new_uuid()),
            "fact_category": category,
            "field_path": f"{category}[]",
            "effective_value_json": value,
            "verification_status": (
                "patient_confirmed" if role == "patient" else "clinician_verified"
            ),
            "reviewer_user_id": str(reviewer),
            "reviewer_role": role,
        },
    )


def _cases(db: Session, patient_id: UUID) -> dict[str, ConditionCase]:
    rows = db.execute(
        select(ConditionCase).where(ConditionCase.patient_id == patient_id)
    ).scalars().all()
    return {r.module_type: r for r in rows}


def test_labs_confirmed_before_diagnosis_are_backfilled(
    client: TestClient, db_session: Session
) -> None:
    patient_id, user_id = _patient(client, "dm.backfill@example.test")
    bus = _bus(db_session)
    doc = new_uuid()

    # Labs first: a lab value alone must NOT open a case for a patient reviewer (rule 1).
    bus.publish(_confirm(patient_id, user_id, "observations", {
        "label": "HbA1c", "code": "hba1c", "value_numeric": 8.1, "unit": "%",
        "effective_at": "2026-10-02T09:00:00+00:00",
    }, document_id=doc))
    bus.publish(_confirm(patient_id, user_id, "observations", {
        "label": "Fasting Glucose", "code": "fasting_glucose", "value_numeric": 7.4,
        "unit": "mmol/L", "effective_at": "2026-10-02T09:00:00+00:00",
    }, document_id=doc))
    assert _cases(db_session, patient_id) == {}

    # Then the explicit diagnosis: opens the case and backfills earlier labs.
    bus.publish(_confirm(patient_id, user_id, "general_conditions", {
        "label": "Type 2 diabetes mellitus", "clinical_status": "active",
    }, document_id=doc))

    db_session.expire_all()
    case = _cases(db_session, patient_id)["diabetes"]
    assert case.status == "active"
    assert case.lead_clinician_id is None
    profile = db_session.get(DiabetesCase, case.id)
    assert profile is not None
    assert profile.diabetes_type == "type_2"
    assert profile.verification_status == "patient_confirmed"
    assert profile.target_fasting_min is None  # pending clinician setup

    hba1c = db_session.execute(select(HbA1cRecord)).scalars().all()
    assert [(r.value_percent, r.verification_status) for r in hba1c] == [
        (8.1, "patient_confirmed")
    ]
    assert hba1c[0].source_document_id == doc
    glucose = db_session.execute(select(GlucoseReading)).scalars().all()
    assert len(glucose) == 1
    assert glucose[0].context == "fasting"
    assert glucose[0].original_unit == "mmol/L"

    timeline = db_session.execute(
        select(TimelineEvent).where(
            TimelineEvent.patient_id == patient_id,
            TimelineEvent.event_type == "ConditionCaseActivated",
        )
    ).scalars().all()
    assert len(timeline) == 1
    assert timeline[0].verification_status == "patient_confirmed"  # never clinician-looking
    measured = db_session.execute(
        select(TimelineEvent).where(
            TimelineEvent.patient_id == patient_id,
            TimelineEvent.data_category == "diabetes",
            TimelineEvent.event_type == "ConditionMeasurementRecorded",
        )
    ).scalars().all()
    assert len(measured) == 2

    # Later labs flow in live, no duplicates on re-confirmation.
    later = _confirm(patient_id, user_id, "observations", {
        "label": "HbA1c", "value_numeric": 7.6, "effective_at": "2026-11-20T09:00:00+00:00",
    }, document_id=new_uuid())
    bus.publish(later)
    bus.publish(_confirm(patient_id, user_id, "general_conditions", {
        "label": "Type 2 diabetes mellitus",
    }, document_id=doc))
    db_session.expire_all()
    assert sorted(r.value_percent for r in db_session.execute(select(HbA1cRecord)).scalars()) == [
        7.6, 8.1,
    ]
    assert len(_cases(db_session, patient_id)) == 1


def test_non_personal_or_inactive_diagnoses_do_not_open_cases(
    client: TestClient, db_session: Session
) -> None:
    patient_id, user_id = _patient(client, "dm.negative@example.test")
    bus = _bus(db_session)
    for label in (
        "Family history of diabetes",
        "No known history of diabetes",
        "Prediabetes",
        "Breast cancer screening",
        "Mother: colon cancer",
    ):
        bus.publish(_confirm(patient_id, user_id, "general_conditions", {"label": label}))
    bus.publish(_confirm(patient_id, user_id, "general_conditions", {
        "label": "Gestational diabetes", "clinical_status": "resolved",
    }))
    db_session.expire_all()
    assert _cases(db_session, patient_id) == {}


def test_non_owner_patient_cannot_open_case(client: TestClient, db_session: Session) -> None:
    patient_id, _ = _patient(client, "dm.owner@example.test")
    _, stranger = _patient(client, "dm.stranger@example.test")
    bus = _bus(db_session)
    bus.publish(_confirm(patient_id, stranger, "general_conditions", {
        "label": "Type 1 diabetes",
    }))
    db_session.expire_all()
    assert _cases(db_session, patient_id) == {}


def test_cancer_diagnosis_opens_case_and_prefills_label_only(
    client: TestClient, db_session: Session
) -> None:
    patient_id, user_id = _patient(client, "onco.prefill@example.test")
    bus = _bus(db_session)
    bus.publish(_confirm(patient_id, user_id, "general_conditions", {
        "label": "Invasive ductal carcinoma, left breast", "clinical_status": "active",
    }))
    db_session.expire_all()
    case = _cases(db_session, patient_id)["cancer"]
    profile = db_session.get(CancerCase, case.id)
    assert profile is not None
    assert profile.diagnosis_label == "Invasive ductal carcinoma, left breast"
    assert profile.verification_status == "patient_confirmed"
    assert profile.stage_summary is None
