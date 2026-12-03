"""FastAPI routes for `patient_core` longitudinal records, encounters, and timeline."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_actor_context
from app.modules.patient_core.dependencies import (
    get_patient_core_policy_engine,
    get_patient_core_service,
)
from app.modules.patient_core.schemas import (
    AllergyCreate,
    AllergyDTO,
    ClinicalConditionCreate,
    ClinicalConditionDTO,
    ClinicalNoteCreate,
    ClinicalNoteDTO,
    ClinicalNoteUpdate,
    EncounterCreate,
    EncounterDTO,
    ObservationCreate,
    ObservationDTO,
    PatientClaimRequest,
    PatientClaimResponseDTO,
    PatientCreateRequest,
    PatientCreateResponseDTO,
    PatientMeResponseDTO,
    PatientProfileDTO,
    PatientProfileUpdate,
    PatientSummaryDTO,
    TimelineEventDTO,
)
from app.modules.patient_core.service import PatientCoreService
from app.security.interfaces import PolicyEngineProtocol
from app.shared.enums import DataCategory
from app.shared.schemas import ActorContext, PaginatedResponse

router = APIRouter(tags=["patient_core"])


@router.post("/patients", response_model=PatientCreateResponseDTO, status_code=201)
def create_patient(
    payload: PatientCreateRequest,
    actor: ActorContext = Depends(get_actor_context),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> PatientCreateResponseDTO:
    return service.create_patient(payload, actor=actor)


@router.post("/patients/claim", response_model=PatientClaimResponseDTO)
def claim_provisional_patient(
    payload: PatientClaimRequest,
    actor: ActorContext = Depends(get_actor_context),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> PatientClaimResponseDTO:
    return service.claim_provisional_patient(payload, actor=actor)


@router.get("/patients/me", response_model=PatientMeResponseDTO)
def get_my_patient(
    actor: ActorContext = Depends(get_actor_context),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> PatientMeResponseDTO:
    return service.get_my_patient(actor=actor)


@router.get("/patients/{patient_id}/summary", response_model=PatientSummaryDTO)
def get_patient_summary(
    patient_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> PatientSummaryDTO:
    decision = policy.authorize(
        actor,
        patient_id=patient_id,
        action="patient.summary.read",
        categories=set(),
        resource_type="patient_summary",
        resource_id=str(patient_id),
    )
    return service.get_patient_summary(patient_id, decision.allowed_categories)


@router.patch("/patients/{patient_id}/profile", response_model=PatientProfileDTO)
def update_patient_profile(
    patient_id: UUID,
    payload: PatientProfileUpdate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> PatientProfileDTO:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="profile.write",
        categories={DataCategory.PROFILE},
        resource_type="patient_profile",
        resource_id=str(patient_id),
    )
    return service.update_profile(patient_id, payload, actor=actor)


@router.get("/patients/{patient_id}/allergies", response_model=list[AllergyDTO])
def list_allergies(
    patient_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> list[AllergyDTO]:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="allergies.read",
        categories={DataCategory.ALLERGIES},
        resource_type="allergy",
    )
    return service.list_allergies(patient_id)


@router.post("/patients/{patient_id}/allergies", response_model=AllergyDTO, status_code=201)
def create_allergy(
    patient_id: UUID,
    payload: AllergyCreate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> AllergyDTO:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="allergies.write",
        categories={DataCategory.ALLERGIES},
        resource_type="allergy",
    )
    return service.create_allergy(patient_id, payload, actor=actor)


@router.get("/patients/{patient_id}/conditions", response_model=list[ClinicalConditionDTO])
def list_conditions(
    patient_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> list[ClinicalConditionDTO]:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="conditions.read",
        categories={DataCategory.GENERAL_CONDITIONS},
        resource_type="clinical_condition",
    )
    return service.list_conditions(patient_id)


@router.post(
    "/patients/{patient_id}/conditions",
    response_model=ClinicalConditionDTO,
    status_code=201,
)
def create_condition(
    patient_id: UUID,
    payload: ClinicalConditionCreate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> ClinicalConditionDTO:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="conditions.write",
        categories={DataCategory.GENERAL_CONDITIONS},
        resource_type="clinical_condition",
    )
    return service.create_condition(patient_id, payload, actor=actor)


@router.get("/patients/{patient_id}/observations", response_model=list[ObservationDTO])
def list_observations(
    patient_id: UUID,
    condition_case_id: UUID | None = Query(default=None),
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> list[ObservationDTO]:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="observations.read",
        categories={DataCategory.OBSERVATIONS},
        resource_type="observation",
    )
    return service.list_observations(patient_id, condition_case_id=condition_case_id)


@router.post(
    "/patients/{patient_id}/observations",
    response_model=ObservationDTO,
    status_code=201,
)
def create_observation(
    patient_id: UUID,
    payload: ObservationCreate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> ObservationDTO:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="observations.write",
        categories={DataCategory.OBSERVATIONS},
        resource_type="observation",
    )
    return service.create_observation(patient_id, payload, actor=actor)


@router.get("/patients/{patient_id}/encounters", response_model=list[EncounterDTO])
def list_encounters(
    patient_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> list[EncounterDTO]:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="encounters.read",
        categories={DataCategory.ENCOUNTERS},
        resource_type="encounter",
    )
    return service.list_encounters(patient_id)


@router.post("/patients/{patient_id}/encounters", response_model=EncounterDTO, status_code=201)
def create_encounter(
    patient_id: UUID,
    payload: EncounterCreate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> EncounterDTO:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="encounters.write",
        categories={DataCategory.ENCOUNTERS},
        resource_type="encounter",
    )
    return service.create_encounter(patient_id, payload, actor=actor)


@router.get("/encounters/{encounter_id}/notes", response_model=list[ClinicalNoteDTO])
def list_encounter_notes(
    encounter_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> list[ClinicalNoteDTO]:
    patient_id = service.get_encounter_patient_id(encounter_id)
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="encounters.read",
        categories={DataCategory.ENCOUNTERS},
        resource_type="clinical_note",
        resource_id=str(encounter_id),
    )
    return service.list_notes(encounter_id)


@router.post(
    "/encounters/{encounter_id}/notes",
    response_model=ClinicalNoteDTO,
    status_code=201,
)
def create_encounter_note(
    encounter_id: UUID,
    payload: ClinicalNoteCreate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> ClinicalNoteDTO:
    patient_id = service.get_encounter_patient_id(encounter_id)
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="encounters.write",
        categories={DataCategory.ENCOUNTERS},
        resource_type="clinical_note",
        resource_id=str(encounter_id),
    )
    return service.create_note(encounter_id, payload, actor=actor)


@router.patch("/encounters/{encounter_id}/notes/{note_id}", response_model=ClinicalNoteDTO)
@router.put("/encounters/{encounter_id}/notes/{note_id}", response_model=ClinicalNoteDTO)
def update_encounter_note(
    encounter_id: UUID,
    note_id: UUID,
    payload: ClinicalNoteUpdate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> ClinicalNoteDTO:
    patient_id = service.get_encounter_patient_id(encounter_id)
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="encounters.write",
        categories={DataCategory.ENCOUNTERS},
        resource_type="clinical_note",
        resource_id=str(note_id),
    )
    return service.update_note(encounter_id, note_id, payload, actor=actor)


@router.post("/encounters/{encounter_id}/notes/{note_id}/sign", response_model=ClinicalNoteDTO)
def sign_encounter_note(
    encounter_id: UUID,
    note_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> ClinicalNoteDTO:
    patient_id = service.get_encounter_patient_id(encounter_id)
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="encounters.sign",
        categories={DataCategory.ENCOUNTERS},
        resource_type="clinical_note",
        resource_id=str(note_id),
    )
    return service.sign_note(encounter_id, note_id, actor=actor)


@router.get("/patients/{patient_id}/timeline", response_model=PaginatedResponse[TimelineEventDTO])
def get_patient_timeline(
    patient_id: UUID,
    condition_case_id: UUID | None = Query(default=None),
    category: DataCategory | None = Query(default=None),
    before: datetime | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_patient_core_policy_engine),
    service: PatientCoreService = Depends(get_patient_core_service),
) -> PaginatedResponse[TimelineEventDTO]:
    required_categories = {category} if category is not None else set()
    decision = policy.authorize(
        actor,
        patient_id=patient_id,
        action="timeline.read",
        categories=required_categories,
        resource_type="timeline",
        resource_id=str(patient_id),
    )
    return service.get_timeline(
        patient_id,
        decision.allowed_categories,
        condition_case_id=condition_case_id,
        category=category,
        before=before,
        limit=limit,
        offset=offset,
    )
