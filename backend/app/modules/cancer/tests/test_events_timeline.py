"""Event contract + multi-condition timeline compatibility (Cancer alongside Diabetes).

`FakeTimelineProjection` is a TEST DOUBLE for Member 2's `patient_core` timeline projector and the
diabetes event below is SYNTHETIC (Member 7's module is not merged). Neither is a real
integration; they verify that cancer events carry what a projector needs to coexist with diabetes
events on one unified timeline without duplication.
"""

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient

from app.events.bus import InProcessEventBus, get_event_bus
from app.events.schemas import DomainEvent
from app.modules.cancer.enums import TreatmentSessionStatus
from app.modules.cancer.schemas import (
    ChemoCycleCreate,
    TreatmentPlanCreate,
    TreatmentSessionCreate,
    TreatmentSessionStatusUpdate,
)
from app.modules.cancer.service import EVENT_CONDITION_MEASUREMENT_RECORDED, CancerService
from app.modules.cancer.tests.conftest import World
from app.shared.enums import ActorRole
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


@dataclass
class TimelineRow:
    source_module: str
    source_id: str
    condition_case_id: str
    data_category: str
    event_time: str
    verification_status: str


class FakeTimelineProjection:
    """Idempotent upsert by natural key (source_module, source_id) — event-contracts.md §3."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], TimelineRow] = {}

    def handle(self, event: DomainEvent) -> None:
        p = event.payload
        key = (event.producer_module, p["record_id"])
        self.rows[key] = TimelineRow(
            source_module=event.producer_module,
            source_id=p["record_id"],
            condition_case_id=p["condition_case_id"],
            data_category=p.get("data_category", p["module_type"]),
            event_time=p["effective_at"],
            verification_status=p["verification_status"],
        )

    def filter(self, category: str | None = None) -> list[TimelineRow]:
        rows = sorted(self.rows.values(), key=lambda r: r.event_time)
        return [r for r in rows if category is None or r.data_category == category]


def _setup_plan_cycle(client: TestClient, world: World) -> str:
    plan = client.post(
        world.url("treatment-plans"),
        headers=world.oncologist.headers,
        json={"regimen_name": "Synthetic regimen A", "planned_cycles": 2,
              "cycles": [{"cycle_number": 1}]},
    ).json()
    return str(plan["cycles"][0]["id"])


def test_cancer_events_follow_contract_and_carry_no_phi(
    client: TestClient, world: World, captured_events: list[DomainEvent]
) -> None:
    cycle_id = _setup_plan_cycle(client, world)
    client.patch(world.url("profile"), headers=world.oncologist.headers,
                 json={"diagnosis_label": "Synthetic diagnosis"})
    assert captured_events == []  # profile & plan authoring are not timeline measurements

    session = client.post(
        world.url("treatment-sessions"), headers=world.oncologist.headers,
        json={"cycle_id": cycle_id, "scheduled_at": (utc_now() + timedelta(days=2)).isoformat()},
        )
    symptom = client.post(
        world.url("symptoms"), headers={**world.patient.headers, "X-Request-Id": "req_sym_1"},
        json={"symptom_name": "Synthetic secret symptom", "severity_grade": 4,
              "patient_note": "Synthetic private note"},
    )
    follow_up = client.post(
        world.url("follow-ups"), headers=world.oncologist.headers,
        json={"due_date": utc_now().date().isoformat()},
    )
    assert {r.status_code for r in (session, symptom, follow_up)} == {201}

    assert [e.payload["record_type"] for e in captured_events] == [
        "treatment_session", "symptom_report", "follow_up",
    ]
    for event in captured_events:
        assert event.event_name == EVENT_CONDITION_MEASUREMENT_RECORDED
        assert event.producer_module == "cancer"
        assert event.patient_id == world.patient.user_id
        assert CONTRACT_PAYLOAD_KEYS <= set(event.payload)
        assert set(event.payload) == CONTRACT_PAYLOAD_KEYS | {"data_category"}
        assert event.payload["condition_case_id"] == str(world.case_id)
        assert event.payload["module_type"] == "cancer"
        assert event.payload["data_category"] == "cancer"
        serialized = event.model_dump_json()
        assert "Synthetic secret symptom" not in serialized
        assert "Synthetic private note" not in serialized

    sym_event = captured_events[1]
    assert sym_event.payload["record_id"] == symptom.json()["id"]
    assert sym_event.payload["verification_status"] == "self_reported"
    assert sym_event.actor_role == ActorRole.PATIENT
    assert sym_event.correlation_id == "req_sym_1"
    assert captured_events[0].payload["verification_status"] == "clinician_verified"


def test_cancer_and_diabetes_events_coexist_on_one_timeline(
    client: TestClient, world: World
) -> None:
    projection = FakeTimelineProjection()
    bus = get_event_bus()
    bus.subscribe(EVENT_CONDITION_MEASUREMENT_RECORDED, "fake_timeline_projection",
                  projection.handle)

    symptom = client.post(
        world.url("symptoms"), headers=world.patient.headers,
        json={"symptom_name": "Fatigue", "severity_grade": 2},
    ).json()

    # SYNTHETIC diabetes event shaped per event-contracts.md (stand-in for Member 7's producer).
    diabetes_payload: dict[str, Any] = {
        "condition_case_id": str(world.diabetes_case_id),
        "module_type": "diabetes",
        "data_category": "diabetes",
        "record_type": "glucose_reading",
        "record_id": str(new_uuid()),
        "effective_at": utc_now().isoformat(),
        "verification_status": "self_reported",
    }
    diabetes_event = DomainEvent(
        event_name=EVENT_CONDITION_MEASUREMENT_RECORDED,
        producer_module="diabetes",
        patient_id=world.patient.user_id,
        payload=diabetes_payload,
    )
    bus.publish(diabetes_event)
    bus.publish(diabetes_event)  # replay of the same event_id is ignored by the bus

    all_rows = projection.filter()
    assert len(all_rows) == 2
    assert {r.condition_case_id for r in all_rows} == {str(world.case_id),
                                                       str(world.diabetes_case_id)}
    cancer_rows = projection.filter("cancer")
    assert [r.source_id for r in cancer_rows] == [symptom["id"]]
    assert [r.source_module for r in projection.filter("diabetes")] == ["diabetes"]


def test_session_status_change_upserts_existing_timeline_row(
    world: World, service: CancerService, service_bus: InProcessEventBus
) -> None:
    """Completing a session re-emits for the same record_id: projection updates, no duplicate."""
    projection = FakeTimelineProjection()
    service_bus.subscribe(EVENT_CONDITION_MEASUREMENT_RECORDED, "fake_timeline_projection",
                          projection.handle)
    actor = world.oncologist.context()
    plan = service.create_treatment_plan(
        world.case_id,
        TreatmentPlanCreate(regimen_name="Synthetic regimen A", planned_cycles=1,
                            cycles=[ChemoCycleCreate(cycle_number=1)]),
        actor=actor,
    )
    session = service.create_treatment_session(
        world.case_id,
        TreatmentSessionCreate(cycle_id=plan.cycles[0].id,
                               scheduled_at=utc_now() + timedelta(days=1)),
        actor=actor,
    )
    before = projection.filter("cancer")
    assert len(before) == 1

    actual_at = utc_now()
    service.update_session_status(
        world.case_id, session.id,
        TreatmentSessionStatusUpdate(status=TreatmentSessionStatus.COMPLETED, actual_at=actual_at),
        actor=actor,
    )
    after = projection.filter("cancer")
    assert len(after) == 1
    assert after[0].source_id == str(session.id)
    assert after[0].event_time == actual_at.isoformat()
