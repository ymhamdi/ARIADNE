"""SQLAlchemy ORM models for the `diabetes` schema (Member 7).

Boundary rules (ADR-002, module-boundaries.md):
- `patient_id`, `condition_case_id`, `source_document_id`, `observation_id`,
  `defined_by_clinician_id`, `assigned_clinician_id`, and `care_task_id` are logical UUID
  references to other modules, validated via service ports—never cross-schema ORM joins.
- Shared medications, allergies, and document bytes are never duplicated here.
- Intentionally NO insulin or medication dose / dose-adjustment columns exist in this schema.
"""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.ids import new_uuid
from app.shared.time import utc_now

SCHEMA = "diabetes"


class _Timestamps:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class DiabetesCase(_Timestamps, Base):
    """Clinician-authored diabetes profile & target range, 1:1 with a registry ConditionCase."""

    __tablename__ = "diabetes_cases"
    __table_args__ = (
        CheckConstraint(
            "target_fasting_min IS NULL OR target_fasting_min > 0",
            name="target_fasting_min_positive",
        ),
        CheckConstraint(
            "target_fasting_max IS NULL OR target_fasting_max > 0",
            name="target_fasting_max_positive",
        ),
        CheckConstraint(
            "target_fasting_min IS NULL OR target_fasting_max IS NULL "
            "OR target_fasting_max > target_fasting_min",
            name="target_fasting_range_valid",
        ),
        {"schema": SCHEMA},
    )

    condition_case_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    diabetes_type: Mapped[str] = mapped_column(String(32), nullable=False)
    diagnosis_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    target_fasting_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_fasting_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)


class DiabetesMonitoringPlan(_Timestamps, Base):
    """Clinician-defined monitoring schedule and instructions for a diabetes case."""

    __tablename__ = "monitoring_plans"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    condition_case_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, unique=True, index=True)
    frequency_instructions: Mapped[str] = mapped_column(Text, nullable=False)
    defined_by_clinician_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)


class GlucoseReading(Base):
    """Blood glucose measurement normalized internally to `mg/dL` with original unit retained."""

    __tablename__ = "glucose_readings"
    __table_args__ = (
        CheckConstraint("value_mg_dl > 0", name="glucose_value_mg_dl_positive"),
        CheckConstraint("original_value > 0", name="glucose_original_value_positive"),
        {"schema": SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    condition_case_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    value_mg_dl: Mapped[float] = mapped_column(Float, nullable=False)
    original_value: Mapped[float] = mapped_column(Float, nullable=False)
    original_unit: Mapped[str] = mapped_column(String(16), nullable=False)
    measured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    context: Mapped[str] = mapped_column(String(32), nullable=False)
    source_device: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class HbA1cRecord(Base):
    """HbA1c lab result linked back to a source document or Patient Core observation."""

    __tablename__ = "hba1c_records"
    __table_args__ = (
        CheckConstraint("value_percent > 0", name="hba1c_value_positive"),
        {"schema": SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    condition_case_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    value_percent: Mapped[float] = mapped_column(Float, nullable=False)
    test_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source_document_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    observation_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class DiabetesSymptomReport(Base):
    """Patient-, caregiver-, or clinician-logged diabetes-related symptom report."""

    __tablename__ = "symptom_reports"
    __table_args__ = (
        CheckConstraint("severity_grade >= 1 AND severity_grade <= 5", name="severity_1_to_5"),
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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class DiabetesFollowUp(_Timestamps, Base):
    """Diabetes review schedule and outstanding lab/check pointer."""

    __tablename__ = "follow_ups"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    condition_case_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    outstanding_test: Mapped[str] = mapped_column(String(200), nullable=False)
    pending_result: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    assigned_clinician_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    care_task_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
