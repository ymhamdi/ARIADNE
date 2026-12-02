"""Service interface protocol for WaselCare's deterministic AI Orchestrator."""

from typing import Protocol
from uuid import UUID

from app.ai.schemas import (
    AIExplanationDTO,
    AIGenerationDTO,
    CitedQARequest,
    CitedQAResponseDTO,
    ConsultationPrepRequest,
    CoordinationFlagDTO,
    CoordinationFlagsResponseDTO,
    HandoverDraftRequest,
    PlainExplainRequest,
)
from app.shared.schemas import ActorContext


class AIOrchestratorProtocol(Protocol):
    """Contract implemented by `AIOrchestratorService` (`member-06-ai-engineering.md`)."""

    def answer_patient_question(
        self,
        patient_id: UUID,
        request: CitedQARequest,
        *,
        actor: ActorContext,
    ) -> CitedQAResponseDTO:
        """Execute permission-filtered RAG Q&A with citation & safety validation."""

    def explain_plain_language(
        self,
        patient_id: UUID,
        request: PlainExplainRequest,
        *,
        actor: ActorContext,
    ) -> AIExplanationDTO:
        """Generate a plain-language draft explanation of permitted clinical text/document."""

    def generate_consultation_prep(
        self,
        patient_id: UUID,
        request: ConsultationPrepRequest,
        *,
        actor: ActorContext,
    ) -> AIGenerationDTO:
        """Compile a condition-aware pre-visit consultation preparation draft."""

    def generate_handover_draft(
        self,
        patient_id: UUID,
        request: HandoverDraftRequest,
        *,
        actor: ActorContext,
    ) -> AIGenerationDTO:
        """Compile a clinical handover draft (`ai_status='draft'`) with citations."""

    def review_ai_output(
        self,
        generation_id: UUID,
        decision: str,
        *,
        actor: ActorContext,
        comment: str | None = None,
    ) -> AIGenerationDTO:
        """Approve or reject a persisted AI draft output and emit AIOutputReviewed."""

    def detect_coordination_flags(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
    ) -> list[CoordinationFlagDTO]:
        """Return non-diagnostic missing-followup and medication inconsistency flags."""

    def get_coordination_flags_report(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
    ) -> CoordinationFlagsResponseDTO:
        """Return persisted CoordinationFlagsResponseDTO with generation tracking."""
