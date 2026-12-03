"""Domain event subscribers for `medication` (FactConfirmed promotion)."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from app.core.db import get_session_factory
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.service import AuditService
from app.modules.medication.service import MedicationService
from app.shared.enums import ActorRole, VerificationStatus

_active_med_event_session: ContextVar[Session | None] = ContextVar(
    "medication_active_event_session",
    default=None,
)


@contextmanager
def use_medication_event_session(db: Session) -> Iterator[None]:
    """Bind the active request DB session for synchronous in-process event handlers."""
    token = _active_med_event_session.set(db)
    try:
        yield
    finally:
        _active_med_event_session.reset(token)


def register_medication_event_handlers(
    event_bus: EventBusProtocol,
    *,
    session_factory: sessionmaker[Session] | None = None,
) -> None:
    """Register idempotent `medication` domain event subscribers."""

    def _run_with_service(fn: Callable[[MedicationService], None]) -> None:
        bound_session = _active_med_event_session.get()
        if bound_session is not None:
            svc = MedicationService(
                bound_session,
                audit_service=AuditService(bound_session),
                event_bus=event_bus,
            )
            fn(svc)
            return

        factory = session_factory or get_session_factory()
        db = factory()
        try:
            svc = MedicationService(
                db,
                audit_service=AuditService(db),
                event_bus=event_bus,
            )
            fn(svc)
        finally:
            db.close()

    def on_fact_confirmed(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        fact_category = str(event.payload.get("fact_category", "")).lower()
        if fact_category not in {"medications", "medication"}:
            return
        if "effective_value_json" not in event.payload:
            return

        fact_id = UUID(str(event.payload["fact_id"]))
        raw_status = str(
            event.payload.get("verification_status", VerificationStatus.PATIENT_CONFIRMED.value)
        )
        verification = VerificationStatus(raw_status)
        reviewer_user_id = UUID(str(event.payload["reviewer_user_id"]))
        reviewer_role = (
            ActorRole(str(event.payload["reviewer_role"]))
            if event.payload.get("reviewer_role")
            else (event.actor_role or ActorRole.PATIENT)
        )
        org_raw = event.payload.get("organization_id")
        organization_id = UUID(str(org_raw)) if org_raw else None
        src_ref = event.payload.get("source_reference")
        patient_id = event.patient_id

        _run_with_service(
            lambda svc: svc.promote_confirmed_fact_medication(
                fact_id=fact_id,
                patient_id=patient_id,
                effective_value_json=dict(event.payload["effective_value_json"]),
                verification_status=verification,
                reviewer_user_id=reviewer_user_id,
                reviewer_role=reviewer_role,
                organization_id=organization_id,
                source_reference=dict(src_ref) if isinstance(src_ref, dict) else None,
            )
        )

    event_bus.subscribe("FactConfirmed", "medication.fact_confirmed", on_fact_confirmed)
