"""Users and role-specific profiles."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.taxonomy import specialty_name_fr
from app.database.base import Base, JSONType, TimestampMixin, UTCDateTime, enum_type
from app.models.enums import DoctorVerification, Language, Role

if TYPE_CHECKING:
    from app.models.directory import HealthcareCenter


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[Role] = mapped_column(enum_type(Role), index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(32))
    preferred_language: Mapped[Language] = mapped_column(enum_type(Language), default=Language.fr)
    is_active: Mapped[bool] = mapped_column(default=True)
    # Incremented on password change / deactivation: older tokens become invalid.
    token_version: Mapped[int] = mapped_column(default=0)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    patient_profile: Mapped[PatientProfile | None] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )
    doctor_profile: Mapped[DoctorProfile | None] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="DoctorProfile.user_id",
        lazy="selectin",
    )

    @property
    def specialty_name(self) -> str | None:
        return self.doctor_profile.specialty_name if self.doctor_profile else None

    @property
    def is_verified_doctor(self) -> bool:
        return (
            self.role == Role.doctor
            and self.doctor_profile is not None
            and self.doctor_profile.verification_status == DoctorVerification.verified
        )


class PatientProfile(TimestampMixin, Base):
    """Minimal patient profile (data minimisation: only what navigation needs)."""

    __tablename__ = "patient_profiles"
    __table_args__ = (
        CheckConstraint(
            "birth_year IS NULL OR (birth_year >= 1900 AND birth_year <= 2100)",
            name="birth_year_range",
        ),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    birth_year: Mapped[int | None]
    governorate: Mapped[str | None] = mapped_column(String(40))
    city: Mapped[str | None] = mapped_column(String(80))
    accessibility_needs: Mapped[list[str]] = mapped_column(JSONType, default=list)

    user: Mapped[User] = relationship(back_populates="patient_profile")


class DoctorProfile(TimestampMixin, Base):
    __tablename__ = "doctor_profiles"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    specialty_code: Mapped[str | None] = mapped_column(
        ForeignKey("specialties.code", ondelete="SET NULL"), index=True
    )
    license_number: Mapped[str | None] = mapped_column(String(64))
    practice_center_id: Mapped[int | None] = mapped_column(
        ForeignKey("healthcare_centers.id", ondelete="SET NULL")
    )
    verification_status: Mapped[DoctorVerification] = mapped_column(
        enum_type(DoctorVerification), default=DoctorVerification.pending, index=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    verification_note: Mapped[str | None] = mapped_column(String(500))

    user: Mapped[User] = relationship(back_populates="doctor_profile", foreign_keys=[user_id])
    practice_center: Mapped[HealthcareCenter | None] = relationship(lazy="selectin")

    @property
    def specialty_name(self) -> str | None:
        return specialty_name_fr(self.specialty_code)

    @property
    def practice_center_name(self) -> str | None:
        return self.practice_center.name if self.practice_center else None
