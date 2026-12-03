"""A follow-up instruction confirmed from a document becomes one care task, with no guessed date."""

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.events.bus import InProcessEventBus
from app.events.schemas import DomainEvent
from app.modules.audit.models import AuditEvent
from app.modules.coordination.events import (
    EVENT_FACT_CONFIRMED,
    register_coordination_event_handlers,
)
from app.modules.coordination.models import CareTask
from app.modules.coordination.tests.conftest import World
from app.shared.ids import new_uuid


@pytest.fixture
def bus(db_session: Session) -> InProcessEventBus:
    bus = InProcessEventBus()
    register_coordination_event_handlers(
        bus, session_factory=sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    )
    return bus


def _confirmed(world: World, **payload: Any) -> DomainEvent:
    return DomainEvent(
        event_name=EVENT_FACT_CONFIRMED,
        producer_module="documents",
        patient_id=world.pid,
        payload={
            "fact_id": str(new_uuid()),
            "document_id": str(new_uuid()),
            "fact_category": "care_tasks",
            "effective_value_json": {"instruction": "Blood pressure check in 2 weeks"},
            "verification_status": "patient_confirmed",
            "reviewer_user_id": str(world.patient.user_id),
            "reviewer_role": "patient",
            "organization_id": None,
            **payload,
        },
    )


def _tasks(db: Session) -> list[CareTask]:
    db.expire_all()
    return list(db.execute(select(CareTask)).scalars())


def test_confirmed_follow_up_becomes_one_open_task_without_a_guessed_date(
    world: World, db_session: Session, bus: InProcessEventBus
) -> None:
    event = _confirmed(world)
    bus.publish(event)
    # The same fact reviewed again arrives as a new event.
    bus.publish(_confirmed(world, fact_id=event.payload["fact_id"]))

    [task] = _tasks(db_session)
    assert task.title == "Blood pressure check in 2 weeks"
    assert task.due_at is None
    assert task.status == "pending"
    assert (task.source_module, str(task.source_id)) == ("document_fact", event.payload["fact_id"])
    assert (task.created_by_user_id, task.created_by_role) == (world.patient.user_id, "patient")

    audit = db_session.execute(
        select(AuditEvent).where(AuditEvent.action == "care_task.create_from_document")
    ).scalars().all()
    assert [a.resource_id for a in audit] == [str(task.id)]


def test_long_instruction_keeps_its_full_text(
    world: World, db_session: Session, bus: InProcessEventBus
) -> None:
    text = "Synthetic instruction " * 20
    bus.publish(_confirmed(world, effective_value_json={"instruction": text}))
    [task] = _tasks(db_session)
    assert len(task.title) == 200
    assert task.description == text.strip()


@pytest.mark.parametrize(
    "payload",
    [
        {"fact_category": "allergies", "effective_value_json": {"substance": "Aspirin"}},
        {"effective_value_json": {}},
        {"effective_value_json": None},
        {"reviewer_user_id": None},
    ],
)
def test_other_or_malformed_facts_create_nothing(
    world: World, db_session: Session, bus: InProcessEventBus, payload: dict[str, Any]
) -> None:
    bus.publish(_confirmed(world, **payload))
    assert _tasks(db_session) == []
