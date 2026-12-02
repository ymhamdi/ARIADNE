"""Domain event subscribers owned by Care Coordination (docs/contracts/event-contracts.md).

Consumes:
- `DocumentProcessingFailed` (producer: Member 6 `ai/doc_intel`) -> a non-blocking
  "document needs a manual check" notification for whoever uploaded it.

Wiring: Member 1's composition root calls `register_coordination_event_handlers(bus)` at start-up
(same pattern as Member 2's `register_patient_core_event_handlers`). Handlers are idempotent by
`(event_id, handler_name)` (bus) and by a natural key (template + document id + recipient).
"""

from collections.abc import Callable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_session_factory
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.coordination.enums import NotificationChannel, NotificationDeliveryStatus
from app.modules.coordination.models import Notification
from app.modules.coordination.notifications import NotificationTemplate
from app.shared.time import utc_now

EVENT_DOCUMENT_PROCESSING_FAILED = "DocumentProcessingFailed"
HANDLER_DOCUMENT_PROCESSING_FAILED = "coordination.notifications.document_processing_failed"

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
