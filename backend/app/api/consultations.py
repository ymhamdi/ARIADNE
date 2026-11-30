"""Consultations recorded by the signed-in patient (docs/API.md §7)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DbSession, PatientUser
from app.models.records import Consultation
from app.schemas.care import ConsultationCreate, ConsultationOut, ConsultationUpdate
from app.services import care_service

router = APIRouter(prefix="/consultations", tags=["consultations"])


@router.get("", response_model=list[ConsultationOut], summary="Mes consultations")
def list_consultations(db: DbSession, patient: PatientUser) -> list[Consultation]:
    return care_service.list_consultations(db, patient.id)


@router.post(
    "", response_model=ConsultationOut, status_code=201, summary="Enregistrer une consultation"
)
def create_consultation(
    data: ConsultationCreate, db: DbSession, patient: PatientUser
) -> Consultation:
    return care_service.create_consultation(db, patient, data)


@router.get("/{consultation_id}", response_model=ConsultationOut, summary="Détail")
def get_consultation(consultation_id: int, db: DbSession, patient: PatientUser) -> Consultation:
    return care_service.get_consultation(db, patient.id, consultation_id)


@router.patch(
    "/{consultation_id}",
    response_model=ConsultationOut,
    summary="Modifier (consultations d'origine clinique : statut uniquement)",
)
def update_consultation(
    consultation_id: int, data: ConsultationUpdate, db: DbSession, patient: PatientUser
) -> Consultation:
    return care_service.update_consultation(db, patient, consultation_id, data)


@router.delete("/{consultation_id}", status_code=204, summary="Supprimer")
def delete_consultation(consultation_id: int, db: DbSession, patient: PatientUser) -> None:
    care_service.delete_consultation(db, patient, consultation_id)
