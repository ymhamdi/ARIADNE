"""Notifications: status-unknown alerts, the overdue sweep, and DocumentProcessingFailed."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.events.bus import InProcessEventBus
from app.events.schemas import DomainEvent
from app.modules.coordination.events import (
    EVENT_DOCUMENT_PROCESSING_FAILED,
    register_coordination_event_handlers,
)
from app.modules.coordination.mocks import MockPatientCoreService
from app.modules.coordination.models import Notification
from app.modules.coordination.notifications import TEMPLATE_TEXTS, NotificationTemplate
from app.modules.coordination.schemas import CareTaskCreate
from app.modules.coordination.service import CoordinationService
from app.modules.coordination.tests.conftest import World
from app.modules.organizations.schemas import CareTeamAssignmentCreate
from app.modules.organizations.service import OrganizationService
from app.shared.enums import DataCategory
from app.shared.ids import new_uuid
from app.shared.time import utc_now


def _notifications(db: Session, status: str = "queued") -> list[Notification]:
    stmt = select(Notification).where(Notification.delivery_status == status)
    return list(db.execute(stmt).scalars().all())


def _by_template(db: Session, template: NotificationTemplate) -> list[Notification]:
    return [n for n in _notifications(db) if n.template_key == template.value]


def _task(service: CoordinationService, world: World, patient_id: UUID | None = None,
          hours: float = 30) -> UUID:
    task = service.create_care_task(
        patient_id or world.pid,
        CareTaskCreate(title="Synthetic follow-up", due_at=utc_now() + timedelta(hours=hours)),
        actor=world.doctor.context(),
    )
    return task.id


def test_status_unknown_alerts_the_clinician_and_asks_the_patient_once(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    task_id = _task(service, world)
    assert len(_by_template(db_session, NotificationTemplate.CARE_TASK_DUE_REMINDER)) == 1

    later = utc_now() + timedelta(days=3)
    service.detect_overdue_tasks(world.pid, now=later)
    service.detect_overdue_tasks(world.pid, now=later)  # second run: nothing new

    [clinician] = _by_template(db_session, NotificationTemplate.CARE_TASK_STATUS_UNKNOWN)
    [patient] = _by_template(db_session, NotificationTemplate.CARE_TASK_CONFIRM_OUTCOME)
    assert clinician.recipient_user_id == world.doctor.user_id
    assert patient.recipient_user_id == world.pid  # Phase 2 identity in the mock
    for note in (clinician, patient):
        assert note.payload_json == {"care_task_id": str(task_id)}  # identifiers only
    # The pre-due reminder is stale once the outcome is unknown.
    assert _by_template(db_session, NotificationTemplate.CARE_TASK_DUE_REMINDER) == []
    [cancelled] = _notifications(db_session, "cancelled")
    assert cancelled.template_key == NotificationTemplate.CARE_TASK_DUE_REMINDER.value


def test_unclaimed_patient_only_alerts_the_clinician(
    service: CoordinationService, world: World, db_session: Session,
    patient_core: MockPatientCoreService,
) -> None:
    patient_core.mark_unclaimed(world.pid)
    _task(service, world)
    service.detect_overdue_tasks(world.pid, now=utc_now() + timedelta(days=3))
    assert len(_by_template(db_session, NotificationTemplate.CARE_TASK_STATUS_UNKNOWN)) == 1
    assert _by_template(db_session, NotificationTemplate.CARE_TASK_CONFIRM_OUTCOME) == []


def test_sweep_flags_every_patient_once(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    other = world.other_patient.user_id
    OrganizationService(db_session).assign_care_team_member(other, CareTeamAssignmentCreate(
        clinician_user_id=world.doctor.user_id, organization_id=world.clinic_id,
        relationship_role="general_practitioner", allowed_categories=[DataCategory.CARE_TASKS]))
    _task(service, world)
    _task(service, world, patient_id=other)
    _task(service, world, hours=24 * 30)  # not due yet

    later = utc_now() + timedelta(days=3)
    assert service.sweep_overdue_tasks(now=later) == 2
    assert service.sweep_overdue_tasks(now=later) == 0
    assert len(_by_template(db_session, NotificationTemplate.CARE_TASK_STATUS_UNKNOWN)) == 2


def test_document_processing_failure_notifies_the_uploader_once(
    world: World, db_session: Session
) -> None:
    bus = InProcessEventBus()
    register_coordination_event_handlers(
        bus, session_factory=sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    )
    register_coordination_event_handlers(bus)  # idempotent registration
    document_id = new_uuid()

    def failed() -> DomainEvent:
        return DomainEvent(
            event_name=EVENT_DOCUMENT_PROCESSING_FAILED,
            producer_module="ai.doc_intel",
            actor_user_id=world.patient.user_id,
            patient_id=world.pid,
            payload={"document_id": str(document_id), "job_id": str(new_uuid()),
                     "error_code": "OCR_LOW_CONFIDENCE"},
        )

    first = failed()
    bus.publish(first)
    bus.publish(first)  # same event replayed
    bus.publish(failed())  # new event, same document
    db_session.expire_all()

    [note] = _by_template(db_session, NotificationTemplate.DOCUMENT_NEEDS_MANUAL_REVIEW)
    assert note.recipient_user_id == world.patient.user_id
    assert note.payload_json == {"document_id": str(document_id),
                                 "error_code": "OCR_LOW_CONFIDENCE"}

    # An event without an uploader is ignored rather than sent to a guessed recipient.
    orphan = failed()
    orphan.actor_user_id = None
    orphan.payload["document_id"] = str(new_uuid())
    bus.publish(orphan)
    db_session.expire_all()
    assert len(_by_template(db_session, NotificationTemplate.DOCUMENT_NEEDS_MANUAL_REVIEW)) == 1


def test_template_wording_never_implies_non_compliance() -> None:
    assert set(TEMPLATE_TEXTS) == set(NotificationTemplate)
    forbidden = ("missed", "non-compliant", "noncompliant", "failed to", "late", "overdue")
    for template in TEMPLATE_TEXTS.values():
        text = f"{template.title} {template.body}".lower()
        assert not any(word in text for word in forbidden), text
