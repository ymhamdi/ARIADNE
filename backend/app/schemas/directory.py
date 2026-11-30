"""Healthcare directory (read + administration)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator

from app.models.enums import CenterType, CenterVerification, ServiceType
from app.schemas.common import OptionalText, ORMModel, SpecialtyCode, Title, _check_governorate

LanguageCode = Literal["ar", "fr", "en"]
Url = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^https?://\S+$")
]
Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


class SpecialtyOut(ORMModel):
    code: str
    name_fr: str
    name_en: str
    name_ar: str


class GovernorateOut(BaseModel):
    name: str
    name_ar: str
    latitude: float
    longitude: float


class ServiceOut(ORMModel):
    id: int
    center_id: int
    specialty_code: str
    specialty_name: str | None
    name: str
    service_type: ServiceType
    description: str | None
    telemedicine_available: bool | None
    appointment_required: bool | None
    availability_info: str | None
    availability_verified_at: datetime | None
    is_active: bool


class CenterOut(ORMModel):
    id: int
    name: str
    center_type: CenterType
    governorate: str
    city: str
    address: str | None
    phone: str | None
    email: str | None
    latitude: float | None
    longitude: float | None
    coordinates_are_approximate: bool
    languages: list[LanguageCode]
    wheelchair_accessible: bool | None
    public_transport_accessible: bool | None
    public_transport_info: str | None
    parking_available: bool | None
    opening_hours: str | None
    cnam_convention: bool | None
    cost_info: str | None
    source: str
    source_url: str | None
    verification_status: CenterVerification
    verified_at: datetime | None
    verification_note: str | None
    is_active: bool
    services: list[ServiceOut]
    created_at: datetime
    updated_at: datetime


class CenterBase(BaseModel):
    name: Title
    center_type: CenterType
    governorate: str
    city: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    address: Line | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = None
    email: EmailStr | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    coordinates_are_approximate: bool = True
    languages: list[LanguageCode] = Field(default_factory=lambda: ["ar", "fr"])
    wheelchair_accessible: bool | None = None
    public_transport_accessible: bool | None = None
    public_transport_info: Line | None = None
    parking_available: bool | None = None
    opening_hours: Line | None = None
    cnam_convention: bool | None = None
    cost_info: Line | None = None
    source: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
    source_url: Url | None = None
    verification_status: CenterVerification = CenterVerification.unverified

    @field_validator("governorate")
    @classmethod
    def _governorate(cls, value: str) -> str:
        canonical = _check_governorate(value)
        if canonical is None:
            raise ValueError("Gouvernorat obligatoire.")
        return canonical


class CenterCreate(CenterBase):
    pass


class CenterUpdate(CenterBase):
    """PUT = full replacement. Fields whose silent reset would be harmful are required."""

    languages: list[LanguageCode]
    verification_status: CenterVerification
    is_active: bool


class CenterVerificationIn(BaseModel):
    verification_status: CenterVerification
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    source: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
        | None
    ) = None
    source_url: Url | None = None


class ServiceBase(BaseModel):
    specialty_code: SpecialtyCode
    name: Title
    service_type: ServiceType = ServiceType.consultation
    description: OptionalText = None
    telemedicine_available: bool | None = None
    appointment_required: bool | None = None
    availability_info: Line | None = None
    # true → availability_verified_at is set to now by the server (and cleared when false)
    availability_verified: bool = False


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(ServiceBase):
    is_active: bool = True
