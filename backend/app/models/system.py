"""Traceability tables: AI interactions and the append-only audit log."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time import utcnow
from app.database.base import Base, JSONType, UTCDateTime, enum_type
from app.models.enums import AIKind, AIStatus, AuditOutcome, Role
from app.models.user import User


class AIInteraction(Base):
    """One call to the local LLM. Stores metadata and the *validated* structured output only —
    never the raw medical text sent to the model (only its length and SHA-256)."""

    __tablename__ = "ai_interactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    kind: Mapped[AIKind] = mapped_column(enum_type(AIKind), index=True)
    model: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(32))
    status: Mapped[AIStatus] = mapped_column(enum_type(AIStatus))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    input_chars: Mapped[int] = mapped_column(Integer, default=0)
    input_sha256: Mapped[str | None] = mapped_column(String(64))
    output: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    error_code: Mapped[str | None] = mapped_column(String(64))


class AuditLog(Base):
    """Append-only security log. ``details`` never contains medical content."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_patient_created", "patient_id", "created_at"),
        Index("ix_audit_logs_actor_created", "actor_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    actor_role: Mapped[Role | None] = mapped_column(enum_type(Role))
    action: Mapped[str] = mapped_column(String(64), index=True)
    resource_type: Mapped[str | None] = mapped_column(String(48))
    resource_id: Mapped[int | None] = mapped_column(Integer)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    outcome: Mapped[AuditOutcome] = mapped_column(
        enum_type(AuditOutcome), default=AuditOutcome.success
    )
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    ip_address: Mapped[str | None] = mapped_column(String(64))

    actor: Mapped[User | None] = relationship(foreign_keys=[actor_id], lazy="selectin")

    @property
    def actor_name(self) -> str | None:
        return self.actor.full_name if self.actor else None
