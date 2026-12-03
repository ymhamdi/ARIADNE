"""SQLAlchemy ORM models for the `medication` schema (`ADR-004`)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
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
from app.shared.enums import DataCategory, PrescriptionStatus, VerificationStatus
from app.shared.ids import new_uuid
from app.shared.time import utc_now


class MedicationStatement(Base):
    """Single reconciled longitudinal medication record per patient."""

    __tablename__ = "medication_statements"
    __table_args__ = {"schema": "medication"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    drug_name: Mapped[str] = mapped_column(String(200), nullable=False)
    drug_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dose_text: Mapped[str] = mapped_column(String(120), nullable=False)
    route: Mapped[str | None] = mapped_column(String(64), nullable=True)
    frequency: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    prescription_line_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("medication.prescription_lines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    recorded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    source_reference_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=VerificationStatus.SELF_REPORTED.value,
    )
    data_category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=DataCategory.MEDICATIONS.value,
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

    case_links: Mapped[list["MedicationCaseLink"]] = relationship(
        back_populates="medication",
        cascade="all, delete-orphan",
    )


class MedicationCaseLink(Base):
    """Links one `MedicationStatement` to multiple condition cases without duplicating rows."""

    __tablename__ = "medication_case_links"
    __table_args__ = (
        UniqueConstraint("medication_id", "condition_case_id", name="uq_med_case_link"),
        {"schema": "medication"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    medication_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("medication.medication_statements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    condition_case_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    indication_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    medication: Mapped["MedicationStatement"] = relationship(back_populates="case_links")


class Prescription(Base):
    """Clinician-authored and signed prescription with opaque pharmacy verification code."""

    __tablename__ = "prescriptions"
    __table_args__ = {"schema": "medication"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    prescriber_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    prescriber_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    organization_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    encounter_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    verification_code_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PrescriptionStatus.SIGNED.value,
    )
    signature_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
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

    lines: Mapped[list["PrescriptionLine"]] = relationship(
        back_populates="prescription",
        cascade="all, delete-orphan",
    )


class PrescriptionLine(Base):
    """Individual prescribed medication line within a `Prescription`."""

    __tablename__ = "prescription_lines"
    __table_args__ = {"schema": "medication"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    prescription_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("medication.prescriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    drug_name: Mapped[str] = mapped_column(String(200), nullable=False)
    drug_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dose_text: Mapped[str] = mapped_column(String(120), nullable=False)
    route: Mapped[str | None] = mapped_column(String(64), nullable=True)
    frequency: Mapped[str | None] = mapped_column(String(120), nullable=True)
    prescribed_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    dispensed_quantity_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_text: Mapped[str | None] = mapped_column(String(120), nullable=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)

    prescription: Mapped["Prescription"] = relationship(back_populates="lines")
    dispense_events: Mapped[list["DispenseEvent"]] = relationship(
        back_populates="prescription_line",
        cascade="all, delete-orphan",
        order_by="DispenseEvent.dispensed_at.asc()",
    )


class DispenseEvent(Base):
    """Pharmacist-recorded partial or full dispensing event."""

    __tablename__ = "dispense_events"
    __table_args__ = {"schema": "medication"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    prescription_line_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("medication.prescription_lines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    pharmacy_org_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    pharmacist_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    dispensed_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    dispense_type: Mapped[str] = mapped_column(String(32), nullable=False)
    dispensed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    prescription_line: Mapped["PrescriptionLine"] = relationship(back_populates="dispense_events")


class MedicationReviewFlag(Base):
    """Non-diagnostic medication review flag for human clinician/pharmacist review."""

    __tablename__ = "medication_review_flags"
    __table_args__ = {"schema": "medication"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    prescription_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    flag_type: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="system_rule")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
