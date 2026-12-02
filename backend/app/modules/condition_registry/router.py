"""FastAPI REST endpoints for shared `condition_registry` (`ADR-008`)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_actor_context
from app.modules.condition_registry.dependencies import get_condition_registry_service
from app.modules.condition_registry.schemas import (
    ConditionCaseCreate,
    ConditionCaseDTO,
    ConditionCaseStatusUpdate,
)
from app.modules.condition_registry.service import ConditionRegistryService
from app.shared.enums import ConditionCaseStatus
from app.shared.schemas import ActorContext

router = APIRouter(tags=["condition-registry"])


@router.get("/patients/{patient_id}/condition-cases", response_model=list[ConditionCaseDTO])
def list_condition_cases(
    patient_id: UUID,
    status: ConditionCaseStatus | None = Query(default=None),
    actor: ActorContext = Depends(get_actor_context),
    service: ConditionRegistryService = Depends(get_condition_registry_service),
) -> list[ConditionCaseDTO]:
    statuses = {status} if status is not None else None
    return service.list_cases_for_actor(patient_id, actor=actor, statuses=statuses)


@router.post(
    "/patients/{patient_id}/condition-cases",
    response_model=ConditionCaseDTO,
    status_code=201,
)
def activate_condition_case(
    patient_id: UUID,
    payload: ConditionCaseCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: ConditionRegistryService = Depends(get_condition_registry_service),
) -> ConditionCaseDTO:
    return service.activate_case(patient_id, payload, actor=actor)


@router.patch("/condition-cases/{case_id}", response_model=ConditionCaseDTO)
def update_condition_case_status(
    case_id: UUID,
    payload: ConditionCaseStatusUpdate,
    actor: ActorContext = Depends(get_actor_context),
    service: ConditionRegistryService = Depends(get_condition_registry_service),
) -> ConditionCaseDTO:
    return service.update_case_status(case_id, payload.status, actor=actor)
