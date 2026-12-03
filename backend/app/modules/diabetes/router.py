"""REST endpoints for the Diabetes module (docs/contracts/api-contracts.md — 'Diabetes Module').

Mounting: Member 1 owns `app/api/v1/router.py`; registration is a one-line PR there:
    api_v1_router.include_router(diabetes_router)
Handlers stay thin: RBAC, audit logging, validation, and events live in `DiabetesService`.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_actor_context
from app.modules.diabetes.dependencies import get_diabetes_service
from app.modules.diabetes.schemas import (
    DiabetesFollowUpCreate,
    DiabetesFollowUpDTO,
    DiabetesProfileDTO,
    DiabetesProfileUpdate,
    DiabetesSymptomReportCreate,
    DiabetesSymptomReportDTO,
    GlucoseReadingCreate,
    GlucoseReadingDTO,
    GlucoseReadingListResponse,
    HbA1cRecordCreate,
    HbA1cRecordDTO,
)
from app.modules.diabetes.service import DiabetesService
from app.shared.schemas import ActorContext, PaginatedResponse

router = APIRouter(prefix="/condition-cases/{case_id}/diabetes", tags=["diabetes"])

Limit = Query(default=20, ge=1, le=100)
Offset = Query(default=0, ge=0)
Days = Query(default=14)


@router.get("/profile", response_model=DiabetesProfileDTO)
def get_diabetes_profile(
    case_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> DiabetesProfileDTO:
    return service.get_profile(case_id, actor=actor)


@router.patch("/profile", response_model=DiabetesProfileDTO)
def upsert_diabetes_profile(
    case_id: UUID,
    payload: DiabetesProfileUpdate,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> DiabetesProfileDTO:
    return service.upsert_profile(case_id, payload, actor=actor)


@router.get("/glucose-readings", response_model=GlucoseReadingListResponse)
def list_glucose_readings(
    case_id: UUID,
    days: int = Days,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> GlucoseReadingListResponse:
    return service.list_glucose_readings(
        case_id,
        actor=actor,
        window_days=days,
        limit=limit,
        offset=offset,
    )


@router.post("/glucose-readings", response_model=GlucoseReadingDTO, status_code=201)
def create_glucose_reading(
    case_id: UUID,
    payload: GlucoseReadingCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> GlucoseReadingDTO:
    return service.create_glucose_reading(case_id, payload, actor=actor)


@router.get("/hba1c", response_model=PaginatedResponse[HbA1cRecordDTO])
def list_hba1c_records(
    case_id: UUID,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> PaginatedResponse[HbA1cRecordDTO]:
    return service.list_hba1c_records(case_id, actor=actor, limit=limit, offset=offset)


@router.post("/hba1c", response_model=HbA1cRecordDTO, status_code=201)
def create_hba1c_record(
    case_id: UUID,
    payload: HbA1cRecordCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> HbA1cRecordDTO:
    return service.create_hba1c_record(case_id, payload, actor=actor)


@router.get("/symptoms", response_model=PaginatedResponse[DiabetesSymptomReportDTO])
def list_diabetes_symptoms(
    case_id: UUID,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> PaginatedResponse[DiabetesSymptomReportDTO]:
    return service.list_symptoms(case_id, actor=actor, limit=limit, offset=offset)


@router.post("/symptoms", response_model=DiabetesSymptomReportDTO, status_code=201)
def create_diabetes_symptom(
    case_id: UUID,
    payload: DiabetesSymptomReportCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> DiabetesSymptomReportDTO:
    return service.create_symptom(case_id, payload, actor=actor)


@router.get("/follow-ups", response_model=PaginatedResponse[DiabetesFollowUpDTO])
def list_diabetes_follow_ups(
    case_id: UUID,
    limit: int = Limit,
    offset: int = Offset,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> PaginatedResponse[DiabetesFollowUpDTO]:
    return service.list_follow_ups(case_id, actor=actor, limit=limit, offset=offset)


@router.post("/follow-ups", response_model=DiabetesFollowUpDTO, status_code=201)
def create_diabetes_follow_up(
    case_id: UUID,
    payload: DiabetesFollowUpCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: DiabetesService = Depends(get_diabetes_service),
) -> DiabetesFollowUpDTO:
    return service.create_follow_up(case_id, payload, actor=actor)
