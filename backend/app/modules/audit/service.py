"""Append-only AuditService implementation."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditEvent
from app.modules.audit.schemas import AuditEventCreate, AuditEventDTO


class AuditService:
    """Writes immutable audit records and serves patient-scoped access history."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def record_event(self, payload: AuditEventCreate) -> UUID:
        event = AuditEvent(
            actor_user_id=payload.actor_user_id,
            actor_role=payload.actor_role.value if payload.actor_role else None,
            organization_id=payload.organization_id,
            patient_id=payload.patient_id,
            action=payload.action,
            resource_type=payload.resource_type,
            resource_id=payload.resource_id,
            purpose=payload.purpose.value if payload.purpose else None,
            outcome=payload.outcome.value,
            request_id=payload.request_id,
            metadata_json=payload.metadata_json,
        )
        self._db.add(event)
        self._db.commit()
        self._db.refresh(event)
        return event.id

    def list_patient_history(
        self,
        patient_id: UUID,
        *,
        limit: int = 20,
        offset: int = 0,
        actor_filter_user_id: UUID | None = None,
        exclude_actor_user_id: UUID | None = None,
    ) -> tuple[list[AuditEventDTO], int]:
        filters = [AuditEvent.patient_id == patient_id]
        if actor_filter_user_id is not None:
            filters.append(AuditEvent.actor_user_id == actor_filter_user_id)
        if exclude_actor_user_id is not None:
            # System events have no actor and stay listed.
            filters.append(
                or_(
                    AuditEvent.actor_user_id.is_(None),
                    AuditEvent.actor_user_id != exclude_actor_user_id,
                )
            )

        total_stmt = select(func.count()).select_from(AuditEvent).where(*filters)
        total = int(self._db.execute(total_stmt).scalar_one())

        rows_stmt = (
            select(AuditEvent)
            .where(*filters)
            .order_by(AuditEvent.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = self._db.execute(rows_stmt).scalars().all()
        return [AuditEventDTO.model_validate(row) for row in rows], total
