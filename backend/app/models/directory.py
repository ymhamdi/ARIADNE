"""Healthcare directory: specialties taxonomy, centres and the services they offer.

Every centre carries its provenance (``source``, ``source_url``) and a verification status.
Synthetic demonstration entries use ``verification_status = synthetic_demo``.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.taxonomy import specialty_name_fr
from app.database.base import Base, JSONType, TimestampMixin, UTCDateTime, enum_type
from app.models.enums import CenterType, CenterVerification, ServiceType


class Specialty(Base):
    __tablename__ = "specialties"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(48), unique=True)
    name_fr: Mapped[str] = mapped_column(String(120))
    name_en: Mapped[str] = mapped_column(String(120))
    name_ar: Mapped[str] = mapped_column(String(120))
    synonyms: Mapped[list[str]] = mapped_column(JSONType, default=list)
    is_active: Mapped[bool] = mapped_column(default=True)


class HealthcareCenter(TimestampMixin, Base):
    __tablename__ = "healthcare_centers"
    __table_args__ = (
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)", name="lat_range"
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)", name="lon_range"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    center_type: Mapped[CenterType] = mapped_column(enum_type(CenterType), index=True)
    governorate: Mapped[str] = mapped_column(String(40), index=True)
    city: Mapped[str] = mapped_column(String(80), index=True)
    address: Mapped[str | None] = mapped_column(String(300))
    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(254))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    coordinates_are_approximate: Mapped[bool] = mapped_column(default=True)
    languages: Mapped[list[str]] = mapped_column(JSONType, default=list)
    wheelchair_accessible: Mapped[bool | None]
    public_transport_accessible: Mapped[bool | None]
    public_transport_info: Mapped[str | None] = mapped_column(String(300))
    parking_available: Mapped[bool | None]
    opening_hours: Mapped[str | None] = mapped_column(String(300))
    cnam_convention: Mapped[bool | None]
    cost_info: Mapped[str | None] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(300))
    source_url: Mapped[str | None] = mapped_column(String(500))
    verification_status: Mapped[CenterVerification] = mapped_column(
        enum_type(CenterVerification), default=CenterVerification.unverified, index=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    verification_note: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(default=True, index=True)

    services: Mapped[list[HealthcareService]] = relationship(
        back_populates="center",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HealthcareService.id",
        lazy="selectin",
    )

    @property
    def active_services(self) -> list[HealthcareService]:
        return [s for s in self.services if s.is_active]


class HealthcareService(TimestampMixin, Base):
    __tablename__ = "healthcare_services"

    id: Mapped[int] = mapped_column(primary_key=True)
    center_id: Mapped[int] = mapped_column(
        ForeignKey("healthcare_centers.id", ondelete="CASCADE"), index=True
    )
    specialty_code: Mapped[str] = mapped_column(
        ForeignKey("specialties.code", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    service_type: Mapped[ServiceType] = mapped_column(enum_type(ServiceType), index=True)
    description: Mapped[str | None] = mapped_column(String(1000))
    telemedicine_available: Mapped[bool | None]
    appointment_required: Mapped[bool | None]
    availability_info: Mapped[str | None] = mapped_column(String(300))
    # Availability is presented as verified ONLY when this timestamp is set.
    availability_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    is_active: Mapped[bool] = mapped_column(default=True)

    center: Mapped[HealthcareCenter] = relationship(back_populates="services")

    @property
    def specialty_name(self) -> str | None:
        return specialty_name_fr(self.specialty_code)
