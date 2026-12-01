"""REST endpoints for the Cancer module (docs/contracts/api-contracts.md — "Cancer Module").

Mounting: Member 1 owns `app/api/v1/router.py`; registration is a one-line PR there:
    api_v1_router.include_router(cancer_router)
Handlers stay thin: authorization, auditing and events live in `CancerService`.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_actor_context
from app.modules.cancer.dependencies import get_cancer_service
from app.modules.cancer.schemas import (
    CancerProfileDTO,
    CancerProfileUpdate,
    CancerSymptomReportCreate,
    CancerSymptomReportDTO,
    OncologyFollowUpCreate,
    OncologyFollowUpDTO,
    TreatmentPlanCreate,
    TreatmentPlanDTO,
    TreatmentSessionCreate,
    TreatmentSessionDTO,
)
from app.modules.cancer.service import CancerService
from app.shared.schemas import ActorContext, PaginatedResponse

router = APIRouter(prefix="/condition-cases/{case_id}/cancer", tags=["cancer"])

Limit = Query(default=20, ge=1, le=100)
Offset = Query(default=0, ge=0)


@router.get("/profile", response_model=CancerProfileDTO)
def get_cancer_profile(
    case_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> CancerProfileDTO:
    return service.get_profile(case_id, actor=actor)


@router.patch("/profile", response_model=CancerProfileDTO)
def upsert_cancer_profile(
    case_id: UUID,
    payload: CancerProfileUpdate,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> CancerProfileDTO:
    return service.upsert_profile(case_id, payload, actor=actor)


@router.get("/treatment-plans", response_model=PaginatedResponse[TreatmentPlanDTO])
def list_treatment_plans(
    case_id: UUID,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> PaginatedResponse[TreatmentPlanDTO]:
    return service.list_treatment_plans(case_id, actor=actor, limit=limit, offset=offset)


@router.post("/treatment-plans", response_model=TreatmentPlanDTO, status_code=201)
def create_treatment_plan(
    case_id: UUID,
    payload: TreatmentPlanCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> TreatmentPlanDTO:
    return service.create_treatment_plan(case_id, payload, actor=actor)


@router.get("/treatment-sessions", response_model=PaginatedResponse[TreatmentSessionDTO])
def list_treatment_sessions(
    case_id: UUID,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> PaginatedResponse[TreatmentSessionDTO]:
    return service.list_treatment_sessions(case_id, actor=actor, limit=limit, offset=offset)


@router.post("/treatment-sessions", response_model=TreatmentSessionDTO, status_code=201)
def create_treatment_session(
    case_id: UUID,
    payload: TreatmentSessionCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> TreatmentSessionDTO:
    return service.create_treatment_session(case_id, payload, actor=actor)


@router.get("/symptoms", response_model=PaginatedResponse[CancerSymptomReportDTO])
def list_symptom_reports(
    case_id: UUID,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> PaginatedResponse[CancerSymptomReportDTO]:
    return service.list_symptoms(case_id, actor=actor, limit=limit, offset=offset)


@router.post("/symptoms", response_model=CancerSymptomReportDTO, status_code=201)
def create_symptom_report(
    case_id: UUID,
    payload: CancerSymptomReportCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> CancerSymptomReportDTO:
    return service.create_symptom(case_id, payload, actor=actor)


@router.get("/follow-ups", response_model=PaginatedResponse[OncologyFollowUpDTO])
def list_follow_ups(
    case_id: UUID,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> PaginatedResponse[OncologyFollowUpDTO]:
    return service.list_follow_ups(case_id, actor=actor, limit=limit, offset=offset)


@router.post("/follow-ups", response_model=OncologyFollowUpDTO, status_code=201)
def create_follow_up(
    case_id: UUID,
    payload: OncologyFollowUpCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: CancerService = Depends(get_cancer_service),
) -> OncologyFollowUpDTO:
    return service.create_follow_up(case_id, payload, actor=actor)
