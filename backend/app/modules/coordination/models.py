"""SQLAlchemy ORM models for the `coordination` schema (Member 4).

Boundary rules (ADR-002, module-boundaries.md):
- `patient_id`, `organization_id`, `*_user_id`, `condition_case_id`, `destination_org_id` and
  `result_document_id` are *logical* UUID references into other modules. They are checked through
  service interfaces, never through cross-schema foreign keys, joins or ORM imports.
- Nothing clinical is duplicated here: no diagnoses, no medication or dose data, no document text.
- `Notification.payload_json` holds identifiers only (no PHI), like domain events.
"""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.ids import new_uuid
from app.shared.time import utc_now

SCHEMA = "coordination"


class _Timestamps:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class _Authorship:
    """Who wrote the row, in which role and organisation (provenance)."""

    created_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    created_by_role: Mapped[str] = mapped_column(String(32), nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)


class CarePlan(_Timestamps, _Authorship, Base):
    """Clinician-approved plan, general or linked to one condition case."""

    __tablename__ = "care_plans"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    condition_case_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    goal_summary: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    review_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class CareTask(_Timestamps, _Authorship, Base):
    """One trackable follow-up action with an owner and an optional due date."""

    __tablename__ = "care_tasks"
    __table_args__ = (
        # Follow-ups synced from condition modules are created at most once.
        UniqueConstraint("source_module", "source_id", name="uq_care_tasks_source"),
        Index("ix_care_tasks_patient_status", "patient_id", "status"),
        {"schema": SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    care_plan_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey(f"{SCHEMA}.care_plans.id", ondelete="SET NULL"), nullable=True
    )
    condition_case_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    task_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_to_user_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    status_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # None = changed by the system (overdue evaluator), never by a guess about the patient.
    status_changed_by_user_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_module: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)


class Appointment(_Timestamps, _Authorship, Base):
    __tablename__ = "appointments"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    clinician_user_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    condition_case_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(nullable=False, default=30)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)


class Referral(_Timestamps, _Authorship, Base):
    __tablename__ = "referrals"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    referring_clinician_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    target_specialty: Mapped[str] = mapped_column(String(100), nullable=False)
    destination_org_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    condition_case_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    # Optional follow-up task created together with the referral ("see the specialist").
    follow_up_task_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)


class TestOrderReference(_Timestamps, _Authorship, Base):
    """Coordination pointer to an external lab/imaging test. Execution happens outside."""

    __test__ = False  # not a pytest test class despite the name
    __tablename__ = "test_order_references"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    requested_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    test_name: Mapped[str] = mapped_column(String(200), nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    result_document_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    care_task_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)


class Notification(Base):
    """Reminder queue / history. Delivery is done by a later worker; nothing is sent here."""

    __tablename__ = "notifications"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    recipient_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    template_key: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
