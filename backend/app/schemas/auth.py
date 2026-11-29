"""Authentication, accounts and profiles."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.security import validate_password_strength
from app.models.enums import DoctorVerification, Language, PreferenceCode, Role
from app.schemas.common import GovernorateName, OptionalSpecialtyCode, ORMModel

Password = Annotated[str, AfterValidator(validate_password_strength)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Phone = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=6, max_length=32, pattern=r"^[+0-9 ()\-.]+$"
    ),
]
RegistrationRole = Literal["patient", "doctor", "caregiver"]


def _lower_email(value: str) -> str:
    return value.strip().lower()


class RegisterIn(BaseModel):
    email: EmailStr
    password: Password
    full_name: FullName
    role: RegistrationRole
    phone: Phone | None = None
    preferred_language: Language = Language.fr
    specialty_code: OptionalSpecialtyCode = None
    license_number: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)] | None
    ) = None

    _email = field_validator("email")(_lower_email)

    @model_validator(mode="after")
    def _doctor_fields(self) -> RegisterIn:
        if self.role == "doctor":
            if not self.specialty_code:
                raise ValueError("La spécialité est obligatoire pour un compte médecin.")
        else:
            self.specialty_code = None
            self.license_number = None
        return self


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)

    _email = field_validator("email")(_lower_email)


class PatientProfileOut(ORMModel):
    birth_year: int | None
    governorate: str | None
    city: str | None
    accessibility_needs: list[PreferenceCode]


class PatientProfileUpdate(BaseModel):
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    governorate: GovernorateName = None
    city: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    accessibility_needs: list[PreferenceCode] | None = None


class DoctorProfileOut(ORMModel):
    specialty_code: str | None
    specialty_name: str | None
    license_number: str | None
    verification_status: DoctorVerification
    verified_at: datetime | None
    practice_center_id: int | None
    practice_center_name: str | None


class UserOut(ORMModel):
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    phone: str | None
    preferred_language: Language
    created_at: datetime
    last_login_at: datetime | None
    patient_profile: PatientProfileOut | None = None
    doctor_profile: DoctorProfileOut | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - OAuth2 token type, not a secret
    expires_in: int
    user: UserOut


class UserUpdate(BaseModel):
    """PATCH semantics: only fields present in the request are changed."""

    full_name: FullName | None = None
    phone: Phone | None = None
    preferred_language: Language | None = None
    patient_profile: PatientProfileUpdate | None = None


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: Password


class AccountDeleteIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)
