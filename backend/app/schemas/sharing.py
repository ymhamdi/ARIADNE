"""Consent-based sharing (patient side) and shared views (doctor / caregiver side)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator, model_validator

from app.models.enums import DocumentCategory, GrantStatus, Role
from app.schemas.common import ClientDateTime, ORMModel

Purpose = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


def _unique(values: list[int] | None) -> list[int] | None:
    return None if values is None else list(dict.fromkeys(values))


class DoctorSearchItem(ORMModel):
    id: int
    full_name: str
    specialty_code: str | None = None
    specialty_name: str | None = None
    practice_center_name: str | None = None


class GranteeOut(ORMModel):
    id: int
    full_name: str
    role: Role
    specialty_name: str | None = None


class GrantDocumentRef(ORMModel):
    id: int
    title: str
    category: DocumentCategory


class GrantPreparationRef(ORMModel):
    id: int
    title: str


class GrantOut(ORMModel):
    id: int
    patient_id: int
    patient_name: str
    grantee: GranteeOut
    purpose: str | None
    documents: list[GrantDocumentRef]
    preparations: list[GrantPreparationRef]
    share_followup: bool
    can_download: bool
    can_add_careplan: bool
    expires_at: datetime | None
    revoked_at: datetime | None
    status: GrantStatus
    created_at: datetime
    updated_at: datetime


class GrantCreate(BaseModel):
    grantee_id: int | None = None
    grantee_email: EmailStr | None = None
    document_ids: list[int] = Field(default_factory=list, max_length=50)
    preparation_ids: list[int] = Field(default_factory=list, max_length=20)
    share_followup: bool = False
    can_download: bool = False
    can_add_careplan: bool = False
    expires_at: ClientDateTime | None = None
    purpose: Purpose | None = None

    _dedupe = field_validator("document_ids", "preparation_ids")(_unique)

    @model_validator(mode="after")
    def _check(self) -> GrantCreate:
        if (self.grantee_id is None) == (self.grantee_email is None):
            raise ValueError("Indiquez soit l'identifiant, soit l'e-mail de la personne autorisée.")
        if not (self.document_ids or self.preparation_ids or self.share_followup):
            raise ValueError("Sélectionnez au moins un élément à partager.")
        if self.grantee_email is not None:
            self.grantee_email = self.grantee_email.strip().lower()
        return self


class GrantUpdate(BaseModel):
    """PATCH semantics."""

    document_ids: list[int] | None = Field(default=None, max_length=50)
    preparation_ids: list[int] | None = Field(default=None, max_length=20)
    share_followup: bool | None = None
    can_download: bool | None = None
    can_add_careplan: bool | None = None
    expires_at: ClientDateTime | None = None
    purpose: Purpose | None = None

    _dedupe = field_validator("document_ids", "preparation_ids")(_unique)


class SharedPatientSummary(BaseModel):
    patient_id: int
    full_name: str
    birth_year: int | None
    grant: GrantOut
    document_count: int
    preparation_count: int


class SharedPatientDetail(BaseModel):
    patient_id: int
    full_name: str
    birth_year: int | None
    governorate: str | None
    city: str | None
    grant: GrantOut
