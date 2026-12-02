"""SQLAlchemy ORM models for the `patient_core` schema (`ADR-004`, `ADR-006`)."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.shared.enums import DataCategory, ProvenanceSourceType, VerificationStatus
from app.shared.ids import new_uuid
from app.shared.time import utc_now


class Patient(Base):
    """Root longitudinal patient identity (claimable by an `iam.users` account)."""

    __tablename__ = "patients"
    __table_args__ = {"schema": "patient_core"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    user_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, unique=True, index=True)
    claim_code_hash: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        unique=True,
        index=True,
    )
    claim_code_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    profile_status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    created_by_user_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    created_by_org_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    profile: Mapped["PatientProfile | None"] = relationship(
        back_populates="patient",
        uselist=False,
        cascade="all, delete-orphan",
    )


class PatientProfile(Base):
    """Demographic & emergency contact details separated from `iam.users`."""

    __tablename__ = "patient_profiles"
    __table_args__ = {"schema": "patient_core"}

    patient_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
        primary_key=True,
    )
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    sex_at_birth: Mapped[str | None] = mapped_column(String(32), nullable=True)
    blood_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    emergency_contact_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    patient: Mapped[Patient] = relationship(back_populates="profile")


class PatientIdentifier(Base):
    """External hospital, clinic, or national dossier identifier linked to a patient."""

    __tablename__ = "patient_identifiers"
    __table_args__ = (
        UniqueConstraint("patient_id", "system", "value", name="uq_patient_identifier"),
        {"schema": "patient_core"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    system: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[str] = mapped_column(String(120), nullable=False)
    issuer_org_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class Allergy(Base):
    """Patient allergy record carrying full provenance and verification metadata."""

    __tablename__ = "allergies"
    __table_args__ = {"schema": "patient_core"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    substance: Mapped[str] = mapped_column(String(200), nullable=False)
    reaction: Mapped[str | None] = mapped_column(String(300), nullable=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="moderate")

    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    source_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=ProvenanceSourceType.PATIENT_INPUT.value,
    )
    source_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    source_fact_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, unique=True)
    source_reference_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=VerificationStatus.SELF_REPORTED.value,
    )
    data_category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=DataCategory.ALLERGIES.value,
    )
    effective_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )


class ClinicalCondition(Base):
    """General medical condition entry optionally linked to a ConditionCase."""

    __tablename__ = "clinical_conditions"
    __table_args__ = {"schema": "patient_core"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    icd_or_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    clinical_status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    onset_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    linked_condition_case_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        nullable=True,
        index=True,
    )

    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    source_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=ProvenanceSourceType.CLINICIAN_ENTRY.value,
    )
    source_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    source_fact_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, unique=True)
    source_reference_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=VerificationStatus.SELF_REPORTED.value,
    )
    data_category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=DataCategory.GENERAL_CONDITIONS.value,
    )
    effective_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )


class Observation(Base):
    """Shared cross-specialty vital sign or general laboratory measurement."""

    __tablename__ = "observations"
    __table_args__ = {"schema": "patient_core"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    value_numeric: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_text: Mapped[str | None] = mapped_column(String(500), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(40), nullable=True)
    condition_case_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, index=True)

    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    source_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=ProvenanceSourceType.PATIENT_INPUT.value,
    )
    source_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    source_fact_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, unique=True)
    source_reference_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=VerificationStatus.SELF_REPORTED.value,
    )
    data_category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=DataCategory.OBSERVATIONS.value,
    )
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )


class Encounter(Base):
    """Clinical consultation, hospitalization, discharge, or telehealth encounter."""

    __tablename__ = "encounters"
    __table_args__ = {"schema": "patient_core"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    clinician_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    encounter_type: Mapped[str] = mapped_column(String(40), nullable=False)
    start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_progress")
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    notes: Mapped[list["ClinicalNote"]] = relationship(
        back_populates="encounter",
        cascade="all, delete-orphan",
    )


class ClinicalNote(Base):
    """Clinician-authored encounter note; immutable once signed."""

    __tablename__ = "clinical_notes"
    __table_args__ = {"schema": "patient_core"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    encounter_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("patient_core.encounters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    author_role: Mapped[str] = mapped_column(String(32), nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    note_type: Mapped[str] = mapped_column(String(40), nullable=False, default="consultation")
    body: Mapped[str] = mapped_column(Text, nullable=False)
    signature_status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    parent_note_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    ai_generation_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    encounter: Mapped[Encounter] = relationship(back_populates="notes")


class TimelineEvent(Base):
    """Materialized unified chronological timeline projection (`ADR-006`)."""

    __tablename__ = "timeline_events"
    __table_args__ = (
        UniqueConstraint(
            "patient_id",
            "source_module",
            "source_type",
            "source_id",
            "event_type",
            name="uq_timeline_source_event",
        ),
        {"schema": "patient_core"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary_snippet: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_module: Mapped[str] = mapped_column(String(64), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    condition_case_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    data_category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
