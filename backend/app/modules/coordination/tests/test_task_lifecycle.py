"""Unit and service-interface tests: state machine, overdue detection, follow-up sync, reminders."""

from datetime import timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.events.bus import InProcessEventBus
from app.events.schemas import DomainEvent
from app.modules.audit.service import AuditService
from app.modules.coordination import enums
from app.modules.coordination.enums import (
    ROLE_TASK_TARGETS,
    TASK_TRANSITIONS,
    TaskSourceModule,
    assert_role_may_set,
    assert_task_transition,
)
from app.modules.coordination.interfaces import CoordinationServiceProtocol
from app.modules.coordination.models import Notification
from app.modules.coordination.schemas import (
    CareTaskCreate,
    CareTaskUpdate,
    FollowUpTaskRequest,
    TestOrderCreate,
)
from app.modules.coordination.service import (
    EVENT_CARE_TASK_CREATED,
    REMINDER_LEAD_TIME,
    CoordinationService,
)
from app.modules.coordination.tests.conftest import World
from app.shared.enums import ActorRole, CareTaskStatus
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.ids import new_uuid
from app.shared.time import ensure_utc, utc_now

# ---------------------------------------------------------------------------------------------
# State machine (pure)
# ---------------------------------------------------------------------------------------------


def test_completed_and_cancelled_are_terminal() -> None:
    assert TASK_TRANSITIONS[CareTaskStatus.COMPLETED] == frozenset()
    assert TASK_TRANSITIONS[CareTaskStatus.CANCELLED] == frozenset()
    with pytest.raises(WaselCareError) as exc:
        assert_task_transition(CareTaskStatus.COMPLETED, CareTaskStatus.PENDING)
    assert exc.value.code == ErrorCode.INVALID_STATE_TRANSITION


@pytest.mark.parametrize("role", list(ActorRole))
def test_no_human_role_can_set_status_unknown(role: ActorRole) -> None:
    with pytest.raises(WaselCareError) as exc:
        assert_role_may_set(role, CareTaskStatus.STATUS_UNKNOWN)
    assert exc.value.status_code == 403


def test_patients_and_caregivers_only_report_progress() -> None:
    progress = {CareTaskStatus.IN_PROGRESS, CareTaskStatus.COMPLETED}
    assert ROLE_TASK_TARGETS[ActorRole.PATIENT] == progress
    assert ROLE_TASK_TARGETS[ActorRole.CAREGIVER] == progress
    for role in (ActorRole.PHARMACIST, ActorRole.CLINIC_STAFF, ActorRole.ADMIN):
        assert role not in ROLE_TASK_TARGETS


def test_module_vocabulary_never_implies_non_compliance() -> None:
    forbidden = ("compli", "missed", "late", "failed_to", "no_show")
    values = [
        member.value
        for obj in vars(enums).values()
        if isinstance(obj, type) and hasattr(obj, "__members__")
        for member in obj  # type: ignore[attr-defined]
    ] + [s.value for s in CareTaskStatus]
    for value in values:
        assert not any(word in value for word in forbidden), value


# ---------------------------------------------------------------------------------------------
# Overdue detection (detect_overdue_tasks)
# ---------------------------------------------------------------------------------------------


def _task(service: CoordinationService, world: World, hours: float = 2, **kw: object):
    payload = CareTaskCreate(
        title=str(kw.pop("title", "Synthetic follow-up visit")),
        due_at=utc_now() + timedelta(hours=hours),
        **kw,  # type: ignore[arg-type]
    )
    return service.create_care_task(world.pid, payload, actor=world.doctor.context())


def test_service_satisfies_protocol(service: CoordinationService) -> None:
    assert isinstance(service, CoordinationServiceProtocol)


def test_detect_overdue_marks_status_unknown_and_audits_once(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    due_soon = _task(service, world, hours=1)
    due_later = _task(service, world, hours=100)
    later = utc_now() + timedelta(hours=3)

    flagged = service.detect_overdue_tasks(world.pid, now=later)
    assert [t.id for t in flagged] == [due_soon.id]
    assert flagged[0].status == CareTaskStatus.STATUS_UNKNOWN
    assert flagged[0].status_changed_by_user_id is None
    assert "unknown" in (flagged[0].status_note or "").lower()

    # Idempotent: a second run flags nothing new and writes no extra audit row.
    again = service.detect_overdue_tasks(world.pid, now=later)
    assert [t.id for t in again] == [due_soon.id]
    rows, _ = AuditService(db_session).list_patient_history(world.pid, limit=100)
    assert sum(r.action == "care_task.flag_status_unknown" for r in rows) == 1

    remaining = service.list_patient_care_tasks(world.pid, statuses={CareTaskStatus.PENDING})
    assert [t.id for t in remaining] == [due_later.id]


def test_completed_tasks_are_never_flagged(service: CoordinationService, world: World) -> None:
    task = _task(service, world, hours=1)
    service.update_care_task(task.id, CareTaskUpdate(status=CareTaskStatus.COMPLETED),
                             actor=world.patient.context())
    assert service.detect_overdue_tasks(world.pid, now=utc_now() + timedelta(days=5)) == []


# ---------------------------------------------------------------------------------------------
# Follow-up sync for condition modules (create_care_task_from_followup)
# ---------------------------------------------------------------------------------------------


def _follow_up(world: World, source_id=None) -> FollowUpTaskRequest:  # type: ignore[no-untyped-def]
    return FollowUpTaskRequest(
        patient_id=world.pid,
        source_module=TaskSourceModule.CANCER,
        source_id=source_id or new_uuid(),
        title="Oncology follow-up: synthetic blood count",
        task_type="lab_test",  # type: ignore[arg-type]
        due_at=utc_now() + timedelta(days=7),
        condition_case_id=new_uuid(),
    )


def test_follow_up_sync_is_idempotent_and_emits_one_event(
    service: CoordinationService, world: World, service_bus: InProcessEventBus
) -> None:
    events: list[DomainEvent] = []
    service_bus.subscribe(EVENT_CARE_TASK_CREATED, "capture", events.append)
    request = _follow_up(world)

    first = service.create_care_task_from_followup(request, actor=world.doctor.context())
    replay = service.create_care_task_from_followup(request, actor=world.doctor.context())

    assert first.id == replay.id
    assert first.source_module == TaskSourceModule.CANCER
    assert first.condition_case_id == request.condition_case_id
    assert len(events) == 1
    assert set(events[0].payload) == {
        "care_task_id", "care_plan_id", "due_at", "assigned_to_user_id", "condition_case_id",
    }  # identifiers only: no title, description or other PHI


def test_follow_up_sync_requires_a_clinician(service: CoordinationService, world: World) -> None:
    with pytest.raises(WaselCareError) as exc:
        service.create_care_task_from_followup(_follow_up(world),
                                               actor=world.patient.context())
    assert exc.value.code == ErrorCode.ACCESS_DENIED_ROLE


def test_follow_up_must_name_its_source_module(world: World) -> None:
    with pytest.raises(ValidationError):
        FollowUpTaskRequest(
            patient_id=world.pid,
            source_module=TaskSourceModule.MANUAL,
            source_id=new_uuid(),
            title="Synthetic",
        )


# ---------------------------------------------------------------------------------------------
# Reminders (Notification queue)
# ---------------------------------------------------------------------------------------------


def _queued(db: Session) -> list[Notification]:
    return list(
        db.execute(select(Notification).where(Notification.delivery_status == "queued"))
        .scalars()
        .all()
    )


def test_reminder_is_queued_before_due_date_and_holds_no_phi(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    task = _task(service, world, hours=72)
    [reminder] = _queued(db_session)
    assert reminder.recipient_user_id == world.pid  # unassigned -> the patient
    assert reminder.payload_json == {"care_task_id": str(task.id)}
    assert task.due_at is not None
    assert ensure_utc(reminder.scheduled_at) == task.due_at - REMINDER_LEAD_TIME
    assert [n.id for n in service.list_queued_notifications(world.pid)] == [reminder.id]


def test_reminders_follow_reschedule_and_completion(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    task = _task(service, world, hours=72)
    new_due = utc_now() + timedelta(days=10)
    service.update_care_task(task.id, CareTaskUpdate(due_at=new_due),
                             actor=world.doctor.context())
    [reminder] = _queued(db_session)
    assert ensure_utc(reminder.scheduled_at) == ensure_utc(new_due) - REMINDER_LEAD_TIME

    service.update_care_task(task.id, CareTaskUpdate(status=CareTaskStatus.COMPLETED),
                             actor=world.patient.context())
    assert _queued(db_session) == []


def test_unclaimed_patient_without_assignee_gets_no_reminder(
    service: CoordinationService, world: World, db_session: Session, patient_core
) -> None:  # type: ignore[no-untyped-def]
    patient_core.mark_unclaimed(world.pid)
    _task(service, world, hours=72)
    assert _queued(db_session) == []


# ---------------------------------------------------------------------------------------------
# Test orders
# ---------------------------------------------------------------------------------------------


def test_test_order_result_closes_its_task(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    order = service.create_test_order(
        world.pid,
        TestOrderCreate(test_name="Synthetic lipid panel",
                        due_at=utc_now() + timedelta(days=14)),
        actor=world.doctor.context(),
    )
    assert order.status == "requested" and order.care_task_id is not None

    document_id = new_uuid()
    done = service.record_test_result(order.id, document_id, actor=world.doctor.context())
    assert done.status == "result_received"
    assert done.result_document_id == document_id

    [task] = service.list_patient_care_tasks(world.pid)
    assert task.id == order.care_task_id
    assert task.status == CareTaskStatus.COMPLETED
    assert _queued(db_session) == []

    with pytest.raises(WaselCareError) as exc:
        service.record_test_result(order.id, new_uuid(), actor=world.doctor.context())
    assert exc.value.code == ErrorCode.INVALID_STATE_TRANSITION


def test_pharmacist_cannot_order_tests(service: CoordinationService, world: World) -> None:
    with pytest.raises(WaselCareError) as exc:
        service.create_test_order(world.pid, TestOrderCreate(test_name="Synthetic"),
                                  actor=world.pharmacist.context())
    assert exc.value.code == ErrorCode.ACCESS_DENIED_ROLE
