"""SQLAlchemy ORM models for the `cancer` schema (Member 5).

Boundary rules (ADR-002, module-boundaries.md):
- `patient_id`, `condition_case_id`, `facility_org_id`, `owner_user_id`, `care_task_id` and
  `clinician_note_ref` are *logical* UUID references to other modules. They are validated via
  service interfaces, never via cross-schema joins or ORM imports.
- No allergies, general medications, or document bytes are duplicated here.
- There is intentionally NO dose / dosage / quantity column anywhere in this schema: the
  platform never stores or computes chemotherapy dosing.
"""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.shared.ids import new_uuid
from app.shared.time import utc_now

SCHEMA = "cancer"


class _Timestamps:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class CancerCase(_Timestamps, Base):
    """Clinician-authored oncology profile, 1:1 with a registry `ConditionCase`."""

    __tablename__ = "cancer_cases"
    __table_args__ = {"schema": SCHEMA}

    condition_case_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    diagnosis_label: Mapped[str] = mapped_column(String(200), nullable=False)
    diagnosis_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    stage_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    oncology_team_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)


class TreatmentPlan(_Timestamps, Base):
    """Clinician-entered regimen/protocol reference. Never selected or computed by the system."""

    __tablename__ = "treatment_plans"
    __table_args__ = (
        CheckConstraint("planned_cycles >= 1", name="planned_cycles_positive"),
        {"schema": SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    condition_case_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    regimen_name: Mapped[str] = mapped_column(String(200), nullable=False)
    protocol_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    planned_cycles: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    approved_by_clinician_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)

    cycles: Mapped[list["ChemoCycle"]] = relationship(
        back_populates="treatment_plan",
        order_by="ChemoCycle.cycle_number",
        cascade="all, delete-orphan",
    )


class ChemoCycle(_Timestamps, Base):
    """One cycle of a treatment plan; organizes treatment sessions."""

    __tablename__ = "chemo_cycles"
    __table_args__ = (
        UniqueConstraint("treatment_plan_id", "cycle_number", name="plan_cycle_number"),
        CheckConstraint("cycle_number >= 1", name="cycle_number_positive"),
        {"schema": SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    treatment_plan_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{SCHEMA}.treatment_plans.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cycle_number: Mapped[int] = mapped_column(Integer, nullable=False)
    planned_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)

    treatment_plan: Mapped[TreatmentPlan] = relationship(back_populates="cycles")


class TreatmentSession(_Timestamps, Base):
    """Planned vs actual chemo/therapy session (facility + clinician note reference only)."""

    __tablename__ = "treatment_sessions"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    cycle_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{SCHEMA}.chemo_cycles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    condition_case_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    facility_org_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actual_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    clinician_note_ref: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)


class CancerSymptomReport(_Timestamps, Base):
    """Reported oncology side effect. Stored and displayed only — never auto-triaged."""

    __tablename__ = "symptom_reports"
    __table_args__ = (
        CheckConstraint(
            "severity_grade >= 1 AND severity_grade <= 5",
            name="severity_grade_range",
        ),
        {"schema": SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    condition_case_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    symptom_name: Mapped[str] = mapped_column(String(120), nullable=False)
    severity_grade: Mapped[int] = mapped_column(Integer, nullable=False)
    onset_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    patient_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)


class OncologyFollowUp(_Timestamps, Base):
    """Oncology review schedule and pending test results."""

    __tablename__ = "follow_ups"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    condition_case_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    requested_tests: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    pending_result: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    owner_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    care_task_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
