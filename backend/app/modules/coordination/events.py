"""Domain event subscribers owned by Care Coordination (docs/contracts/event-contracts.md).

Consumes:
- `DocumentProcessingFailed` (producer: Member 6 `ai/doc_intel`) -> a non-blocking
  "document needs a manual check" notification for whoever uploaded it.
- `FactConfirmed` (producer: Member 2 `documents`) with category `care_tasks` -> one care task, so a
  follow-up instruction a person confirmed from a document is tracked instead of forgotten. It has
  no due date: "in 2 weeks" is never turned into a guessed day. `CareTaskCreated` is not published,
  because the timeline shows that event as clinician-verified; the timeline already has the
  confirmed fact with the reviewer's real status.

Wiring: Member 1's composition root calls `register_coordination_event_handlers(bus)` at start-up
(same pattern as Member 2's `register_patient_core_event_handlers`). Handlers are idempotent by
`(event_id, handler_name)` (bus) and by a natural key (template + document id + recipient).
"""

from collections.abc import Callable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_session_factory
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.schemas import AuditEventCreate
from app.modules.audit.service import AuditService
from app.modules.coordination.enums import (
    CareTaskType,
    NotificationChannel,
    NotificationDeliveryStatus,
    TaskSourceModule,
)
from app.modules.coordination.models import CareTask, Notification
from app.modules.coordination.notifications import NotificationTemplate
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    AuditOutcome,
    CareTaskStatus,
    DataCategory,
)
from app.shared.time import utc_now

EVENT_DOCUMENT_PROCESSING_FAILED = "DocumentProcessingFailed"
HANDLER_DOCUMENT_PROCESSING_FAILED = "coordination.notifications.document_processing_failed"
EVENT_FACT_CONFIRMED = "FactConfirmed"
HANDLER_FACT_CONFIRMED = "coordination.care_tasks.fact_confirmed"
TITLE_MAX = 200

SessionFactory = Callable[[], Session]


def register_coordination_event_handlers(
    event_bus: EventBusProtocol,
    *,
    session_factory: SessionFactory | None = None,
) -> None:
    """Subscribe coordination's handlers. Safe to call more than once (bus de-duplicates names)."""

    def open_session() -> Session:
        factory = session_factory or get_session_factory()
        return factory()

    def on_document_processing_failed(event: DomainEvent) -> None:
        document_id = event.payload.get("document_id")
        if event.patient_id is None or event.actor_user_id is None or not document_id:
            return  # nobody to tell, or a malformed event: never guess a recipient
        db = open_session()
        try:
            if _already_notified(db, event.actor_user_id, str(document_id)):
                return
            db.add(
                Notification(
                    recipient_user_id=event.actor_user_id,
                    patient_id=event.patient_id,
                    channel=NotificationChannel.IN_APP.value,
                    template_key=NotificationTemplate.DOCUMENT_NEEDS_MANUAL_REVIEW.value,
                    payload_json={
                        "document_id": str(document_id),
                        "error_code": str(event.payload.get("error_code", "unknown")),
                    },
                    scheduled_at=utc_now(),
                    delivery_status=NotificationDeliveryStatus.QUEUED.value,
                )
            )
            db.commit()
        finally:
            db.close()

    def on_fact_confirmed(event: DomainEvent) -> None:
        payload = event.payload
        if event.patient_id is None:
            return
        if payload.get("fact_category") != DataCategory.CARE_TASKS.value:
            return
        value = payload.get("effective_value_json")
        text = (
            str(
                value.get("instruction")
                or value.get("task")
                or value.get("follow_up")
                or value.get("description")
                or value.get("label")
                or value.get("value")
                or ""
            ).strip()
            if isinstance(value, dict)
            else ""
        )
        if len(text) < 2 or not payload.get("fact_id") or not payload.get("reviewer_user_id"):
            return  # nothing a person could act on, or a malformed event
        fact_id = UUID(str(payload["fact_id"]))
        reviewer_id = UUID(str(payload["reviewer_user_id"]))
        role = ActorRole(str(payload.get("reviewer_role") or ActorRole.PATIENT.value))
        org_raw = payload.get("organization_id")
        organization_id = UUID(str(org_raw)) if org_raw else None
        db = open_session()
        try:
            task = CareTask(
                patient_id=event.patient_id,
                task_type=CareTaskType.OTHER.value,
                title=text if len(text) <= TITLE_MAX else f"{text[: TITLE_MAX - 1]}…",
                description=text if len(text) > TITLE_MAX else None,
                status=CareTaskStatus.PENDING.value,
                source_module=TaskSourceModule.DOCUMENT_FACT.value,
                source_id=fact_id,
                created_by_user_id=reviewer_id,
                created_by_role=role.value,
                organization_id=organization_id,
            )
            db.add(task)
            try:
                db.flush()
            except IntegrityError:
                db.rollback()  # this fact already has its task
                return
            AuditService(db).record_event(
                AuditEventCreate(
                    actor_user_id=reviewer_id,
                    actor_role=role,
                    organization_id=organization_id,
                    patient_id=event.patient_id,
                    action="care_task.create_from_document",
                    resource_type="care_task",
                    resource_id=str(task.id),
                    purpose=(
                        AccessPurpose.SELF_MANAGEMENT
                        if role == ActorRole.PATIENT
                        else AccessPurpose.CARE_COORDINATION
                    ),
                    outcome=AuditOutcome.ALLOWED,
                    request_id=event.correlation_id or str(event.event_id),
                    metadata_json={"fact_id": str(fact_id)},
                )
            )
            db.commit()
        finally:
            db.close()

    event_bus.subscribe(EVENT_FACT_CONFIRMED, HANDLER_FACT_CONFIRMED, on_fact_confirmed)
    event_bus.subscribe(
        EVENT_DOCUMENT_PROCESSING_FAILED,
        HANDLER_DOCUMENT_PROCESSING_FAILED,
        on_document_processing_failed,
    )


def _already_notified(db: Session, recipient: UUID, document_id: str) -> bool:
    rows = db.execute(
        select(Notification).where(
            Notification.recipient_user_id == recipient,
            Notification.template_key == NotificationTemplate.DOCUMENT_NEEDS_MANUAL_REVIEW.value,
        )
    ).scalars()
    return any(row.payload_json.get("document_id") == document_id for row in rows)
