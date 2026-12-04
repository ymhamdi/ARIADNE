"""Professional Workspaces BFF endpoints (docs/contracts/api-contracts.md — Member 4 section).

Mounting: Member 1 owns `app/api/v1/router.py`; registration is a one-line PR there:
    api_v1_router.include_router(workspaces_router)
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_actor_context
from app.modules.workspaces.dependencies import get_workspace_service
from app.modules.workspaces.schemas import (
    ClinicianShareQrCreate,
    ClinicianShareQrDTO,
    ClinicianShareQrResolveDTO,
    DoctorPatientBriefDTO,
    DoctorRosterDTO,
    PharmacyDispenseHistoryDTO,
)
from app.modules.workspaces.service import WorkspaceService
from app.shared.schemas import ActorContext

router = APIRouter(prefix="/workspaces", tags=["professional-workspaces"])


@router.get("/doctor/patients", response_model=DoctorRosterDTO)
def get_doctor_roster(
    actor: ActorContext = Depends(get_actor_context),
    service: WorkspaceService = Depends(get_workspace_service),
) -> DoctorRosterDTO:
    return service.get_doctor_roster(actor=actor)


@router.get("/doctor/patients/{patient_id}/brief", response_model=DoctorPatientBriefDTO)
def get_doctor_brief(
    patient_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    service: WorkspaceService = Depends(get_workspace_service),
) -> DoctorPatientBriefDTO:
    return service.get_doctor_brief(patient_id, actor=actor)


@router.post("/doctor/share-qr", response_model=ClinicianShareQrDTO)
def create_doctor_share_qr(
    payload: ClinicianShareQrCreate | None = None,
    actor: ActorContext = Depends(get_actor_context),
    service: WorkspaceService = Depends(get_workspace_service),
) -> ClinicianShareQrDTO:
    return service.create_clinician_share_qr(
        actor=actor,
        payload=payload or ClinicianShareQrCreate(),
    )


@router.get("/share-qr/resolve", response_model=ClinicianShareQrResolveDTO)
def resolve_doctor_share_qr(
    token: str = Query(min_length=16),
    actor: ActorContext = Depends(get_actor_context),
    service: WorkspaceService = Depends(get_workspace_service),
) -> ClinicianShareQrResolveDTO:
    return service.resolve_clinician_share_qr(actor=actor, token=token)


@router.get("/pharmacy/dispense-history", response_model=PharmacyDispenseHistoryDTO)
def get_pharmacy_dispense_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(get_actor_context),
    service: WorkspaceService = Depends(get_workspace_service),
) -> PharmacyDispenseHistoryDTO:
    return service.get_pharmacy_dispense_history(actor=actor, limit=limit, offset=offset)
