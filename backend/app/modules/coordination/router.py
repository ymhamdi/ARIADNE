"""REST endpoints for Care Coordination (docs/contracts/api-contracts.md — Member 4 section).

Mounting: Member 1 owns `app/api/v1/router.py`; registration is a one-line PR there:
    api_v1_router.include_router(coordination_router)
Handlers stay thin: authorization, auditing and events live in `CoordinationService`.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_actor_context
from app.modules.coordination.dependencies import get_coordination_service
from app.modules.coordination.schemas import (
    AppointmentCreate,
    AppointmentDTO,
    CarePlanCreate,
    CarePlanDTO,
    CareTaskCreate,
    CareTaskDTO,
    CareTaskUpdate,
    ReferralCreate,
    ReferralDTO,
)
from app.modules.coordination.service import CoordinationService
from app.shared.enums import CareTaskStatus
from app.shared.schemas import ActorContext, PaginatedResponse

router = APIRouter(tags=["care-coordination"])

Limit = Query(default=20, ge=1, le=100)
Offset = Query(default=0, ge=0)


@router.get("/patients/{patient_id}/care-plans", response_model=PaginatedResponse[CarePlanDTO])
def list_care_plans(
    patient_id: UUID,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: CoordinationService = Depends(get_coordination_service),
) -> PaginatedResponse[CarePlanDTO]:
    return service.list_care_plans(patient_id, actor=actor, limit=limit, offset=offset)


@router.post("/patients/{patient_id}/care-plans", response_model=CarePlanDTO, status_code=201)
def create_care_plan(
    patient_id: UUID,
    payload: CarePlanCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: CoordinationService = Depends(get_coordination_service),
) -> CarePlanDTO:
    return service.create_care_plan(patient_id, payload, actor=actor)


@router.get("/patients/{patient_id}/care-tasks", response_model=PaginatedResponse[CareTaskDTO])
def list_care_tasks(
    patient_id: UUID,
    status: CareTaskStatus | None = None,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: CoordinationService = Depends(get_coordination_service),
) -> PaginatedResponse[CareTaskDTO]:
    return service.list_care_tasks(
        patient_id, actor=actor, status=status, limit=limit, offset=offset
    )


@router.post("/patients/{patient_id}/care-tasks", response_model=CareTaskDTO, status_code=201)
def create_care_task(
    patient_id: UUID,
    payload: CareTaskCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: CoordinationService = Depends(get_coordination_service),
) -> CareTaskDTO:
    return service.create_care_task(patient_id, payload, actor=actor)


@router.patch("/care-tasks/{task_id}", response_model=CareTaskDTO)
def update_care_task(
    task_id: UUID,
    payload: CareTaskUpdate,
    actor: ActorContext = Depends(get_actor_context),
    service: CoordinationService = Depends(get_coordination_service),
) -> CareTaskDTO:
    return service.update_care_task(task_id, payload, actor=actor)


@router.get(
    "/patients/{patient_id}/appointments", response_model=PaginatedResponse[AppointmentDTO]
)
def list_appointments(
    patient_id: UUID,
    upcoming: bool = False,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: CoordinationService = Depends(get_coordination_service),
) -> PaginatedResponse[AppointmentDTO]:
    return service.list_appointments(
        patient_id, actor=actor, upcoming_only=upcoming, limit=limit, offset=offset
    )


@router.post(
    "/patients/{patient_id}/appointments", response_model=AppointmentDTO, status_code=201
)
def create_appointment(
    patient_id: UUID,
    payload: AppointmentCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: CoordinationService = Depends(get_coordination_service),
) -> AppointmentDTO:
    return service.create_appointment(patient_id, payload, actor=actor)


@router.get("/patients/{patient_id}/referrals", response_model=PaginatedResponse[ReferralDTO])
def list_referrals(
    patient_id: UUID,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: CoordinationService = Depends(get_coordination_service),
) -> PaginatedResponse[ReferralDTO]:
    return service.list_referrals(patient_id, actor=actor, limit=limit, offset=offset)


@router.post("/patients/{patient_id}/referrals", response_model=ReferralDTO, status_code=201)
def create_referral(
    patient_id: UUID,
    payload: ReferralCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: CoordinationService = Depends(get_coordination_service),
) -> ReferralDTO:
    return service.create_referral(patient_id, payload, actor=actor)
