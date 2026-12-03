"""FastAPI routes for `caregivers` invitations, acceptance, and delegated views."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_actor_context
from app.modules.caregivers.dependencies import get_caregiver_service
from app.modules.caregivers.schemas import (
    CaregiverInvitationAcceptResponseDTO,
    CaregiverInvitationCreate,
    CaregiverInvitationCreatedDTO,
    CaregiverInvitationDTO,
    CaregiverInvitationStatus,
    CaregiverPatientLinkDTO,
    CaregiverPatientSummaryDTO,
)
from app.modules.caregivers.service import CaregiverService
from app.shared.enums import DataCategory
from app.shared.schemas import ActorContext

router = APIRouter(tags=["caregivers"])


@router.post(
    "/patients/{patient_id}/caregivers/invitations",
    response_model=CaregiverInvitationCreatedDTO,
    status_code=201,
)
def create_caregiver_invitation(
    patient_id: UUID,
    payload: CaregiverInvitationCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: CaregiverService = Depends(get_caregiver_service),
) -> CaregiverInvitationCreatedDTO:
    return service.create_invitation(patient_id, payload, actor=actor)


@router.get(
    "/patients/{patient_id}/caregivers/invitations",
    response_model=list[CaregiverInvitationDTO],
)
def list_caregiver_invitations(
    patient_id: UUID,
    status: CaregiverInvitationStatus | None = Query(default=None),
    actor: ActorContext = Depends(get_actor_context),
    service: CaregiverService = Depends(get_caregiver_service),
) -> list[CaregiverInvitationDTO]:
    return service.list_invitations(patient_id, actor=actor, status=status)


@router.delete(
    "/patients/{patient_id}/caregivers/invitations/{invitation_id}",
    response_model=CaregiverInvitationDTO,
)
def revoke_caregiver_invitation(
    patient_id: UUID,
    invitation_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    service: CaregiverService = Depends(get_caregiver_service),
) -> CaregiverInvitationDTO:
    return service.revoke_invitation(patient_id, invitation_id, actor=actor)


@router.post(
    "/caregivers/invitations/{token}/accept",
    response_model=CaregiverInvitationAcceptResponseDTO,
)
def accept_caregiver_invitation(
    token: str,
    actor: ActorContext = Depends(get_actor_context),
    service: CaregiverService = Depends(get_caregiver_service),
) -> CaregiverInvitationAcceptResponseDTO:
    return service.accept_invitation(token, actor=actor)


@router.get("/caregivers/patients", response_model=list[CaregiverPatientLinkDTO])
def list_caregiver_patients(
    actor: ActorContext = Depends(get_actor_context),
    service: CaregiverService = Depends(get_caregiver_service),
) -> list[CaregiverPatientLinkDTO]:
    return service.list_caregiver_patients(actor=actor)


@router.get(
    "/caregivers/patients/{patient_id}/summary",
    response_model=CaregiverPatientSummaryDTO,
)
def get_caregiver_patient_summary(
    patient_id: UUID,
    category: DataCategory | None = Query(default=None),
    actor: ActorContext = Depends(get_actor_context),
    service: CaregiverService = Depends(get_caregiver_service),
) -> CaregiverPatientSummaryDTO:
    return service.get_caregiver_patient_summary(patient_id, actor=actor, category=category)
