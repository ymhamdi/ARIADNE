"""Synthetic test-data builders (lead-owned). All data is fictional; e-mails use example.com."""

from __future__ import annotations

import hashlib
import itertools
import secrets
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.core.taxonomy import GOVERNORATES_BY_NAME
from app.core.time import utcnow
from app.models import (
    AccessPermission,
    CenterType,
    CenterVerification,
    ConsultationPreparation,
    DoctorProfile,
    DoctorVerification,
    DocumentCategory,
    HealthcareCenter,
    HealthcareService,
    MedicalDocument,
    PatientProfile,
    PreparationStatus,
    Role,
    ServiceType,
    TextSource,
    User,
)

DEFAULT_PASSWORD = "Password1234"
_seq = itertools.count(1)


def make_user(
    db: Session,
    *,
    role: Role = Role.patient,
    email: str | None = None,
    password: str = DEFAULT_PASSWORD,
    full_name: str | None = None,
    is_active: bool = True,
    verified: bool = True,
    specialty_code: str = "general_medicine",
    governorate: str | None = None,
    city: str | None = None,
    birth_year: int | None = None,
) -> User:
    n = next(_seq)
    user = User(
        email=email or f"{role.value}{n}@example.com",
        password_hash=hash_password(password),
        role=role,
        full_name=full_name or f"{role.value.title()} Fictif {n}",
        is_active=is_active,
    )
    if role == Role.patient:
        user.patient_profile = PatientProfile(
            governorate=governorate, city=city, birth_year=birth_year, accessibility_needs=[]
        )
    if role == Role.doctor:
        user.doctor_profile = DoctorProfile(
            specialty_code=specialty_code,
            license_number=f"DEMO-{n:04d}",
            verification_status=DoctorVerification.verified
            if verified
            else DoctorVerification.pending,
            verified_at=utcnow() if verified else None,
        )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def auth_headers(user: User) -> dict[str, str]:
    token, _ = create_access_token(user.id, user.role.value, user.token_version)
    return {"Authorization": f"Bearer {token}"}


def make_center(
    db: Session,
    *,
    name: str | None = None,
    governorate: str = "Tunis",
    city: str | None = None,
    specialty_codes: Iterable[str] = ("general_medicine",),
    service_type: ServiceType = ServiceType.consultation,
    verification_status: CenterVerification = CenterVerification.synthetic_demo,
    center_type: CenterType = CenterType.medical_office,
    with_coordinates: bool = True,
    **attrs: Any,
) -> HealthcareCenter:
    n = next(_seq)
    gov = GOVERNORATES_BY_NAME[governorate]
    center = HealthcareCenter(
        name=name or f"Centre Démo {n} (fictif)",
        center_type=center_type,
        governorate=governorate,
        city=city or governorate,
        latitude=gov.latitude if with_coordinates else None,
        longitude=gov.longitude if with_coordinates else None,
        languages=attrs.pop("languages", ["ar", "fr"]),
        source="Jeu de données synthétique de test",
        verification_status=verification_status,
        **attrs,
    )
    for code in specialty_codes:
        center.services.append(
            HealthcareService(
                specialty_code=code, name=f"Consultation {code} (démo)", service_type=service_type
            )
        )
    db.add(center)
    db.commit()
    db.refresh(center)
    return center


def make_document(
    db: Session,
    patient: User,
    *,
    title: str = "Compte rendu fictif",
    category: DocumentCategory = DocumentCategory.medical_report,
    text_content: str | None = None,
    **attrs: Any,
) -> MedicalDocument:
    """A document row WITHOUT a stored file (use the upload API when the file matters)."""
    payload = (text_content or title).encode("utf-8")
    doc = MedicalDocument(
        patient_id=patient.id,
        title=title,
        category=category,
        original_filename="document-fictif.pdf",
        stored_filename=secrets.token_hex(16),
        mime_type="application/pdf",
        size_bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
        text_content=text_content,
        text_source=TextSource.manual if text_content else TextSource.none,
        **attrs,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def make_preparation(
    db: Session,
    patient: User,
    *,
    title: str = "Préparation fictive",
    status: PreparationStatus = PreparationStatus.ready,
    content: dict[str, Any] | None = None,
) -> ConsultationPreparation:
    prep = ConsultationPreparation(
        patient_id=patient.id,
        title=title,
        status=status,
        inputs={
            "reason": "Contrôle (fictif)",
            "symptoms": [],
            "questions": [],
            "info_to_share": [],
            "document_ids": [],
            "consultation_ids": [],
        },
        content=content,
    )
    db.add(prep)
    db.commit()
    db.refresh(prep)
    return prep


def make_grant(
    db: Session,
    patient: User,
    grantee: User,
    *,
    documents: Iterable[MedicalDocument] = (),
    preparations: Iterable[ConsultationPreparation] = (),
    share_followup: bool = False,
    can_download: bool = False,
    can_add_careplan: bool = False,
    expires_at: datetime | None = None,
    revoked_at: datetime | None = None,
) -> AccessPermission:
    grant = AccessPermission(
        patient_id=patient.id,
        grantee_id=grantee.id,
        share_followup=share_followup,
        can_download=can_download,
        can_add_careplan=can_add_careplan,
        expires_at=expires_at,
        revoked_at=revoked_at,
    )
    grant.documents.extend(documents)
    grant.preparations.extend(preparations)
    db.add(grant)
    db.commit()
    db.refresh(grant)
    return grant
