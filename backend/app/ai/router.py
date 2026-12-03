"""FastAPI router for `/api/v1/ai/*` endpoints (`docs/contracts/api-contracts.md`)."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.adapters.live_services import (
    LiveCancerAdapter,
    LiveConditionRegistryAdapter,
    LiveCoordinationAdapter,
    LiveDiabetesAdapter,
    LiveMedicationAdapter,
    LivePatientCoreAdapter,
)
from app.ai.orchestrator.service import AIOrchestratorService
from app.ai.schemas import (
    AIExplanationDTO,
    AIGenerationDTO,
    AIReviewRequest,
    CitedQARequest,
    CitedQAResponseDTO,
    ConsultationPrepRequest,
    CoordinationFlagsResponseDTO,
    HandoverDraftRequest,
    PlainExplainRequest,
)
from app.core.db import get_db
from app.core.dependencies import (
    get_actor_context,
    get_audit_service,
    get_event_bus_dep,
    get_policy_engine,
)
from app.events.bus import EventBusProtocol
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.cancer.dependencies import get_cancer_service
from app.modules.cancer.interfaces import CancerServiceProtocol
from app.modules.condition_registry.dependencies import get_condition_registry_service
from app.modules.condition_registry.interfaces import ConditionRegistryServiceProtocol
from app.modules.coordination.dependencies import get_coordination_service
from app.modules.coordination.interfaces import CoordinationServiceProtocol
from app.modules.diabetes.dependencies import get_diabetes_service
from app.modules.diabetes.interfaces import DiabetesServiceProtocol
from app.modules.medication.dependencies import get_medication_service
from app.modules.medication.interfaces import MedicationServiceProtocol
from app.modules.patient_core.dependencies import get_patient_core_service
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.security.interfaces import PolicyEngineProtocol
from app.shared.schemas import ActorContext

router = APIRouter(prefix="/ai", tags=["ai-assistant"])


def get_ai_orchestrator(
    db: Session = Depends(get_db),
    policy_engine: PolicyEngineProtocol = Depends(get_policy_engine),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
    patient_core: PatientCoreServiceProtocol = Depends(get_patient_core_service),
    medication: MedicationServiceProtocol = Depends(get_medication_service),
    coordination: CoordinationServiceProtocol = Depends(get_coordination_service),
    condition_registry: ConditionRegistryServiceProtocol = Depends(get_condition_registry_service),
    cancer: CancerServiceProtocol = Depends(get_cancer_service),
    diabetes: DiabetesServiceProtocol = Depends(get_diabetes_service),
) -> AIOrchestratorService:
    """Build the orchestrator on the real module services: no MOCK_ADAPTER reaches the API."""
    return AIOrchestratorService(
        db,
        policy_engine=policy_engine,
        audit_service=audit_service,
        event_bus=event_bus,
        patient_core=LivePatientCoreAdapter(patient_core),
        medication_service=LiveMedicationAdapter(medication),
        coordination_service=LiveCoordinationAdapter(coordination),
        condition_registry=LiveConditionRegistryAdapter(condition_registry),
        cancer_service=LiveCancerAdapter(cancer),
        diabetes_service=LiveDiabetesAdapter(diabetes),
    )


@router.post("/patients/{patient_id}/qa", response_model=CitedQAResponseDTO)
def ai_patient_qa(
    patient_id: UUID,
    payload: CitedQARequest,
    actor: ActorContext = Depends(get_actor_context),
    orchestrator: AIOrchestratorService = Depends(get_ai_orchestrator),
    db: Session = Depends(get_db),
) -> CitedQAResponseDTO:
    res = orchestrator.answer_patient_question(patient_id, payload, actor=actor)
    db.commit()
    return res


@router.post("/patients/{patient_id}/explain", response_model=AIExplanationDTO)
def ai_plain_explain(
    patient_id: UUID,
    payload: PlainExplainRequest,
    actor: ActorContext = Depends(get_actor_context),
    orchestrator: AIOrchestratorService = Depends(get_ai_orchestrator),
    db: Session = Depends(get_db),
) -> AIExplanationDTO:
    res = orchestrator.explain_plain_language(patient_id, payload, actor=actor)
    db.commit()
    return res


@router.post("/patients/{patient_id}/consultation-prep", response_model=AIGenerationDTO)
def ai_consultation_prep(
    patient_id: UUID,
    payload: ConsultationPrepRequest,
    actor: ActorContext = Depends(get_actor_context),
    orchestrator: AIOrchestratorService = Depends(get_ai_orchestrator),
    db: Session = Depends(get_db),
) -> AIGenerationDTO:
    res = orchestrator.generate_consultation_prep(patient_id, payload, actor=actor)
    db.commit()
    return res


@router.post("/patients/{patient_id}/handover-draft", response_model=AIGenerationDTO)
def ai_handover_draft(
    patient_id: UUID,
    payload: HandoverDraftRequest,
    actor: ActorContext = Depends(get_actor_context),
    orchestrator: AIOrchestratorService = Depends(get_ai_orchestrator),
    db: Session = Depends(get_db),
) -> AIGenerationDTO:
    res = orchestrator.generate_handover_draft(patient_id, payload, actor=actor)
    db.commit()
    return res


@router.post("/outputs/{generation_id}/review", response_model=AIGenerationDTO)
def ai_review_output(
    generation_id: UUID,
    payload: AIReviewRequest,
    actor: ActorContext = Depends(get_actor_context),
    orchestrator: AIOrchestratorService = Depends(get_ai_orchestrator),
    db: Session = Depends(get_db),
) -> AIGenerationDTO:
    res = orchestrator.review_ai_output(
        generation_id,
        payload.decision,
        actor=actor,
        comment=payload.comment,
    )
    db.commit()
    return res


@router.get(
    "/patients/{patient_id}/coordination-flags",
    response_model=CoordinationFlagsResponseDTO,
)
def ai_coordination_flags(
    patient_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    orchestrator: AIOrchestratorService = Depends(get_ai_orchestrator),
    db: Session = Depends(get_db),
) -> CoordinationFlagsResponseDTO:
    res = orchestrator.get_coordination_flags_report(patient_id, actor=actor)
    db.commit()
    return res
