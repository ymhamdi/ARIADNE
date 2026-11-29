"""Patient-owned care records: documents, consultations, care plans, appointments,
reminders and consultation preparations. Every row belongs to exactly one patient
(``patient_id``) and is deleted with the patient's account."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, JSONType, TimestampMixin, UTCDateTime, enum_type
from app.models.enums import (
    AppointmentKind,
    AppointmentStatus,
    CarePlanStatus,
    ConsultationStatus,
    DocumentCategory,
    OcrStatus,
    PreparationStatus,
    RecordSource,
    Role,
    TextSource,
)

if TYPE_CHECKING:
    from app.models.directory import HealthcareCenter
    from app.models.user import User


class Consultation(TimestampMixin, Base):
    __tablename__ = "consultations"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    doctor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    center_id: Mapped[int | None] = mapped_column(
        ForeignKey("healthcare_centers.id", ondelete="SET NULL")
    )
    provider_name: Mapped[str | None] = mapped_column(String(200))
    specialty_code: Mapped[str | None] = mapped_column(String(48))
    consulted_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    reason: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    outcome_summary: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ConsultationStatus] = mapped_column(
        enum_type(ConsultationStatus), default=ConsultationStatus.done
    )
    source: Mapped[RecordSource] = mapped_column(
        enum_type(RecordSource), default=RecordSource.patient
    )
    is_simulated: Mapped[bool] = mapped_column(default=False)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    doctor: Mapped[User | None] = relationship(foreign_keys=[doctor_id], lazy="selectin")
    center: Mapped[HealthcareCenter | None] = relationship(lazy="selectin")
    documents: Mapped[list[MedicalDocument]] = relationship(
        back_populates="consultation", lazy="selectin"
    )

    @property
    def doctor_name(self) -> str | None:
        return self.doctor.full_name if self.doctor else None

    @property
    def center_name(self) -> str | None:
        return self.center.name if self.center else None

    @property
    def document_ids(self) -> list[int]:
        return [d.id for d in self.documents]


class MedicalDocument(TimestampMixin, Base):
    __tablename__ = "medical_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    consultation_id: Mapped[int | None] = mapped_column(
        ForeignKey("consultations.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[DocumentCategory] = mapped_column(enum_type(DocumentCategory), index=True)
    document_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(64), unique=True)
    mime_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    is_encrypted: Mapped[bool] = mapped_column(default=True)
    text_content: Mapped[str | None] = mapped_column(Text)
    text_source: Mapped[TextSource] = mapped_column(enum_type(TextSource), default=TextSource.none)
    ocr_status: Mapped[OcrStatus] = mapped_column(
        enum_type(OcrStatus), default=OcrStatus.not_needed
    )
    ai_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    ai_summary_generated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    consultation: Mapped[Consultation | None] = relationship(back_populates="documents")

    @property
    def has_text(self) -> bool:
        return bool(self.text_content and self.text_content.strip())

    @property
    def has_ai_summary(self) -> bool:
        return self.ai_summary is not None


class CarePlan(TimestampMixin, Base):
    """A follow-up instruction. Clinician-authored items are the source of follow-up dates;
    patient-authored items record what the patient was told (labelled as such in the UI)."""

    __tablename__ = "care_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    consultation_id: Mapped[int | None] = mapped_column(
        ForeignKey("consultations.id", ondelete="SET NULL")
    )
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    author_role: Mapped[Role] = mapped_column(enum_type(Role))
    author_name: Mapped[str] = mapped_column(String(120))  # snapshot kept if the author is deleted
    title: Mapped[str] = mapped_column(String(200))
    instructions: Mapped[str] = mapped_column(Text)
    follow_up_date: Mapped[date | None] = mapped_column(Date, index=True)
    status: Mapped[CarePlanStatus] = mapped_column(
        enum_type(CarePlanStatus), default=CarePlanStatus.active
    )


class Appointment(TimestampMixin, Base):
    """The patient's own record of an appointment. WASSEL CARE never books real appointments."""

    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    care_plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("care_plans.id", ondelete="SET NULL")
    )
    center_id: Mapped[int | None] = mapped_column(
        ForeignKey("healthcare_centers.id", ondelete="SET NULL")
    )
    provider_name: Mapped[str | None] = mapped_column(String(200))
    specialty_code: Mapped[str | None] = mapped_column(String(48))
    scheduled_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    status: Mapped[AppointmentStatus] = mapped_column(
        enum_type(AppointmentStatus), default=AppointmentStatus.planned
    )
    kind: Mapped[AppointmentKind] = mapped_column(
        enum_type(AppointmentKind), default=AppointmentKind.patient_recorded
    )
    notes: Mapped[str | None] = mapped_column(Text)

    center: Mapped[HealthcareCenter | None] = relationship(lazy="selectin")

    @property
    def center_name(self) -> str | None:
        return self.center.name if self.center else None


class Reminder(TimestampMixin, Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    remind_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    appointment_id: Mapped[int | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="SET NULL")
    )
    care_plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("care_plans.id", ondelete="SET NULL")
    )
    is_done: Mapped[bool] = mapped_column(default=False)


class ConsultationPreparation(TimestampMixin, Base):
    """Structured pre-consultation summary: patient inputs, validated AI draft, edited content."""

    __tablename__ = "consultation_preparations"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    appointment_id: Mapped[int | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[PreparationStatus] = mapped_column(
        enum_type(PreparationStatus), default=PreparationStatus.draft
    )
    inputs: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    ai_draft: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    content: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    ai_meta: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    validation: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    generated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
