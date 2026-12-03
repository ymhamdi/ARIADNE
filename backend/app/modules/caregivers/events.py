"""Domain event subscribers for `caregivers` (reacts to `ConsentRevoked`)."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.db import get_session_factory
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.caregivers.models import CaregiverInvitation
from app.shared.time import utc_now

EVENT_CONSENT_REVOKED = "ConsentRevoked"
HANDLER_CONSENT_REVOKED = "caregivers.consent_revoked"

_active_event_session: ContextVar[Session | None] = ContextVar(
    "caregivers_active_event_session",
    default=None,
)


@contextmanager
def use_caregivers_event_session(db: Session) -> Iterator[None]:
    """Bind the active request DB session for synchronous in-process event handlers."""
    token = _active_event_session.set(db)
    try:
        yield
    finally:
        try:
            _active_event_session.reset(token)
        except ValueError:
            _active_event_session.set(None)


def register_caregivers_event_handlers(
    event_bus: EventBusProtocol,
    *,
    session_factory: sessionmaker[Session] | None = None,
) -> None:
    """Subscribe idempotent `caregivers` handlers to domain events."""

    def _run_with_db(fn: Callable[[Session], None]) -> None:
        bound_session = _active_event_session.get()
        if bound_session is not None:
            fn(bound_session)
            return

        factory = session_factory or get_session_factory()
        db = factory()
        try:
            fn(db)
        finally:
            db.close()

    def on_consent_revoked(event: DomainEvent) -> None:
        raw_grant_id = event.payload.get("grant_id")
        if not raw_grant_id:
            return
        try:
            grant_id = UUID(str(raw_grant_id))
        except ValueError:
            return

        def _mark_revoked(db: Session) -> None:
            rows = (
                db.execute(
                    select(CaregiverInvitation).where(
                        CaregiverInvitation.grant_id == grant_id,
                        CaregiverInvitation.status != "revoked",
                    )
                )
                .scalars()
                .all()
            )
            if not rows:
                return
            now = utc_now()
            for row in rows:
                row.status = "revoked"
                row.revoked_at = now
            db.commit()

        _run_with_db(_mark_revoked)

    event_bus.subscribe(
        EVENT_CONSENT_REVOKED,
        HANDLER_CONSENT_REVOKED,
        on_consent_revoked,
    )
