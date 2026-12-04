"""Deterministic 6-step AI Workflow Orchestrator (`docs/ai/ai-orchestration.md`)."""

from collections import defaultdict
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.adapters.interfaces import (
    CancerServiceProtocol,
    ConditionRegistryServiceProtocol,
    CoordinationServiceProtocol,
    DiabetesServiceProtocol,
    MedicationServiceProtocol,
    PatientCoreServiceProtocol,
)
from app.ai.adapters.mock_services import (
    MockCancerService,
    MockConditionRegistryService,
    MockCoordinationService,
    MockDiabetesService,
    MockMedicationService,
    MockPatientCoreService,
)
from app.ai.capabilities.consult_and_handover import (
    gather_permitted_patient_context,
    run_consultation_prep,
    run_handover_draft,
)
from app.ai.capabilities.coord_flags import detect_coordination_flags_for_patient
from app.ai.capabilities.patient_qa import run_patient_qa
from app.ai.capabilities.plain_explain import run_plain_explain
from app.ai.gateway.interfaces import ModelGatewayProtocol
from app.ai.gateway.providers import get_model_gateway
from app.ai.models import AIGeneration
from app.ai.orchestrator.validators import (
    validate_and_filter_citations,
    validate_no_autonomous_directives,
)
from app.ai.rag.retriever import PermissionFilteredRetriever
from app.ai.registry.prompts import PromptRegistryService
from app.ai.schemas import (
    AI_DRAFT_BANNER,
    AIExplanationDTO,
    AIGenerationDTO,
    CitationDTO,
    CitedQARequest,
    CitedQAResponseDTO,
    ConsultationPrepRequest,
    CoordinationFlagDTO,
    CoordinationFlagsResponseDTO,
    HandoverDraftRequest,
    PlainExplainRequest,
)
from app.events.bus import EventBusProtocol, get_event_bus
from app.events.schemas import DomainEvent
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.security.interfaces import PolicyEngineProtocol
from app.shared.enums import (
    ActorRole,
    AIOutputStatus,
    AuditOutcome,
    DataCategory,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext
from app.shared.time import utc_now

_AI_BLOCKED_ROLES = {ActorRole.PHARMACIST, ActorRole.CLINIC_STAFF, ActorRole.ADMIN}


class AIOrchestratorService:
    """Executes permission-first, safety-validated, auditable AI workflows."""

    def __init__(
        self,
        db: Session,
        *,
        policy_engine: PolicyEngineProtocol,
        audit_service: AuditServiceProtocol,
        event_bus: EventBusProtocol | None = None,
        gateway: ModelGatewayProtocol | None = None,
        patient_core: PatientCoreServiceProtocol | None = None,
        medication_service: MedicationServiceProtocol | None = None,
        coordination_service: CoordinationServiceProtocol | None = None,
        condition_registry: ConditionRegistryServiceProtocol | None = None,
        cancer_service: CancerServiceProtocol | None = None,
        diabetes_service: DiabetesServiceProtocol | None = None,
    ) -> None:
        self._db = db
        self._policy = policy_engine
        self._audit = audit_service
        self._event_bus = event_bus or get_event_bus()
        self._gateway = gateway or get_model_gateway()
        self._prompts = PromptRegistryService(db)
        self._retriever = PermissionFilteredRetriever(db, gateway=self._gateway)
        # Explicit MOCK_ADAPTER defaults until M1/M2/M4/M5/M7 services merge
        self._patient_core = patient_core or MockPatientCoreService()
        self._medication = medication_service or MockMedicationService()
        self._coordination = coordination_service or MockCoordinationService()
        self._condition_registry = condition_registry or MockConditionRegistryService()
        self._cancer = cancer_service or MockCancerService()
        self._diabetes = diabetes_service or MockDiabetesService()

    def _authorize_and_resolve_scope(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        required_categories: set[DataCategory] | None = None,
    ) -> set[DataCategory]:
        """Step 1: Enforce PolicyEngine.authorize AND PolicyEngine.get_allowed_categories first."""
        if actor.active_role in _AI_BLOCKED_ROLES:
            # Delegate to PolicyEngine so denial is properly audited & typed
            self._policy.authorize(
                actor,
                patient_id=patient_id,
                action=action,
                categories={DataCategory.DOCUMENTS},
                resource_type="ai_assistant",
            )

        self._policy.authorize(
            actor,
            patient_id=patient_id,
            action=action,
            categories=required_categories or set(),
            resource_type="ai_assistant",
        )
        allowed = self._policy.get_allowed_categories(actor, patient_id=patient_id)
        if not allowed:
            self._audit.record_event(
                AuditEventCreate(
                    actor_user_id=actor.user_id,
                    actor_role=actor.active_role,
                    organization_id=actor.organization_id,
                    patient_id=patient_id,
                    action=action,
                    resource_type="ai_assistant",
                    purpose=actor.purpose,
                    outcome=AuditOutcome.DENIED,
                    request_id=actor.request_id,
                    metadata_json={"reason": "EMPTY_ALLOWED_CATEGORIES"},
                )
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_SCOPE,
                message="Actor has no permitted data categories for AI assistance.",
            )
        return allowed

    def _persist_generation(
        self,
        *,
        patient_id: UUID,
        actor: ActorContext,
        capability_name: str,
        model_provider: str,
        model_name: str,
        prompt_version: str,
        input_refs: dict[str, Any],
        output_json: dict[str, Any],
        citations: list[CitationDTO],
        ai_status: AIOutputStatus,
    ) -> AIGeneration:
        row = AIGeneration(
            patient_id=patient_id,
            actor_user_id=actor.user_id,
            capability_name=capability_name,
            model_provider=model_provider,
            model_name=model_name,
            prompt_version=prompt_version,
            input_refs_json=input_refs,
            output_json=output_json,
            citations_json=[c.model_dump(mode="json") for c in citations],
            ai_status=ai_status.value,
        )
        self._db.add(row)
        self._db.flush()

        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action=f"ai.{capability_name}",
                resource_type="ai_generation",
                resource_id=str(row.id),
                purpose=actor.purpose,
                outcome=AuditOutcome.ALLOWED,
                request_id=actor.request_id,
                metadata_json={
                    "model_provider": model_provider,
                    "model_name": model_name,
                    "prompt_version": prompt_version,
                    "ai_status": ai_status.value,
                    "citation_count": len(citations),
                },
            )
        )
        return row

    @staticmethod
    def _pages_map_from_chunks(chunks: list[Any]) -> dict[UUID, set[int]]:
        pages: dict[UUID, set[int]] = defaultdict(set)
        for chunk in chunks:
            pages[chunk.document_id].add(chunk.page_number)
        return pages

    def answer_patient_question(
        self,
        patient_id: UUID,
        request: CitedQARequest,
        *,
        actor: ActorContext,
    ) -> CitedQAResponseDTO:
        allowed = self._authorize_and_resolve_scope(
            actor, patient_id=patient_id, action="ai.query"
        )
        prompt_spec = self._prompts.get_active_prompt("patient_qa")
        structured_context, _ = gather_permitted_patient_context(
            patient_id=patient_id,
            actor=actor,
            allowed_categories=allowed,
            patient_core=self._patient_core,
            medication_service=self._medication,
            coordination_service=self._coordination,
            condition_registry=self._condition_registry,
            cancer_service=self._cancer,
            diabetes_service=self._diabetes,
            retriever=self._retriever,
            query_hint=request.question,
        )
        gw_result, chunks = run_patient_qa(
            patient_id=patient_id,
            request=request,
            allowed_categories=allowed,
            retriever=self._retriever,
            gateway=self._gateway,
            prompt_spec=prompt_spec,
            structured_context=structured_context,
        )

        answer = str(gw_result.content.get("answer", "")).strip()
        insufficient = bool(gw_result.content.get("insufficient_evidence", False))
        uncertainty_note = gw_result.content.get("uncertainty_note")

        validate_no_autonomous_directives(
            [answer],
            permitted_verbatim_snippets=[c.content_text for c in chunks],
        )
        valid_citations, had_unverified = validate_and_filter_citations(
            gw_result.citations,
            permitted_pages_by_doc=self._permitted_doc_pages_with_context(
                chunks, structured_context
            ),
        )
        has_structured_records = any(
            structured_context.get(k)
            for k in (
                "condition_summaries",
                "allergies",
                "general_conditions",
                "observations",
                "medications",
                "open_tasks",
            )
        )
        missing_cits = (
            not valid_citations
            and not insufficient
            and not gw_result.content.get("safety_refusal")
            and (gw_result.provider == "mock" or bool(chunks) or not has_structured_records)
        )
        ai_status = (
            AIOutputStatus.NEEDS_REVIEW
            if (had_unverified or missing_cits)
            else AIOutputStatus.DRAFT
        )
        if gw_result.content.get("safety_refusal"):
            ai_status = AIOutputStatus.NEEDS_REVIEW

        row = self._persist_generation(
            patient_id=patient_id,
            actor=actor,
            capability_name="patient_qa",
            model_provider=gw_result.provider,
            model_name=gw_result.model_name,
            prompt_version=prompt_spec.version,
            input_refs={
                "question": request.question,
                "allowed_categories": sorted(c.value for c in allowed),
                "chunk_ids": [str(c.chunk_id) for c in chunks],
                "condition_count": len(structured_context.get("condition_summaries", [])),
            },
            output_json={
                "answer": answer,
                "insufficient_evidence": insufficient,
                "uncertainty_note": uncertainty_note,
            },
            citations=valid_citations,
            ai_status=ai_status,
        )
        return CitedQAResponseDTO(
            generation_id=row.id,
            patient_id=patient_id,
            question=request.question,
            answer=answer,
            citations=valid_citations,
            ai_status=ai_status,
            is_draft=True,
            draft_banner=AI_DRAFT_BANNER,
            insufficient_evidence=insufficient,
            uncertainty_note=uncertainty_note,
            model_provider=gw_result.provider,
            model_name=gw_result.model_name,
            prompt_version=prompt_spec.version,
            allowed_categories=sorted(allowed, key=lambda c: c.value),
            created_at=row.created_at,
        )

    def explain_plain_language(
        self,
        patient_id: UUID,
        request: PlainExplainRequest,
        *,
        actor: ActorContext,
    ) -> AIExplanationDTO:
        allowed = self._authorize_and_resolve_scope(
            actor, patient_id=patient_id, action="ai.explain"
        )
        prompt_spec = self._prompts.get_active_prompt("plain_explain")
        gw_result, chunks = run_plain_explain(
            patient_id=patient_id,
            request=request,
            allowed_categories=allowed,
            retriever=self._retriever,
            gateway=self._gateway,
            prompt_spec=prompt_spec,
        )

        plain_summary = str(gw_result.content.get("plain_summary", ""))
        takeaways = [str(x) for x in gw_result.content.get("key_takeaways", [])]
        questions = [str(x) for x in gw_result.content.get("questions_for_doctor", [])]
        insufficient = bool(gw_result.content.get("insufficient_evidence", False))
        uncertainty_note = gw_result.content.get("uncertainty_note")

        validate_no_autonomous_directives(
            [plain_summary, *takeaways],
            permitted_verbatim_snippets=[c.content_text for c in chunks],
        )
        valid_citations, had_unverified = validate_and_filter_citations(
            gw_result.citations,
            permitted_pages_by_doc=self._pages_map_from_chunks(chunks),
        )
        ai_status = AIOutputStatus.NEEDS_REVIEW if had_unverified else AIOutputStatus.DRAFT

        row = self._persist_generation(
            patient_id=patient_id,
            actor=actor,
            capability_name="plain_explain",
            model_provider=gw_result.provider,
            model_name=gw_result.model_name,
            prompt_version=prompt_spec.version,
            input_refs={
                "document_id": str(request.document_id) if request.document_id else None,
                "allowed_categories": sorted(c.value for c in allowed),
            },
            output_json={
                "plain_summary": plain_summary,
                "key_takeaways": takeaways,
                "questions_for_doctor": questions,
                "insufficient_evidence": insufficient,
                "uncertainty_note": uncertainty_note,
            },
            citations=valid_citations,
            ai_status=ai_status,
        )
        return AIExplanationDTO(
            generation_id=row.id,
            patient_id=patient_id,
            plain_summary=plain_summary,
            key_takeaways=takeaways,
            questions_for_doctor=questions,
            citations=valid_citations,
            ai_status=ai_status,
            is_draft=True,
            draft_banner=AI_DRAFT_BANNER,
            insufficient_evidence=insufficient,
            uncertainty_note=uncertainty_note,
            model_provider=gw_result.provider,
            model_name=gw_result.model_name,
            prompt_version=prompt_spec.version,
            created_at=row.created_at,
        )

    def _permitted_doc_pages_with_context(
        self, chunks: list[Any], context: dict[str, Any]
    ) -> dict[UUID, set[int]]:
        pages = self._pages_map_from_chunks(chunks)
        for cit in context.get("citations", []):
            doc_id = UUID(str(cit["document_id"]))
            page_no = cit.get("page_number")
            if page_no is not None:
                pages[doc_id].add(int(page_no))
            else:
                pages.setdefault(doc_id, set())
        return pages

    def generate_consultation_prep(
        self,
        patient_id: UUID,
        request: ConsultationPrepRequest,
        *,
        actor: ActorContext,
    ) -> AIGenerationDTO:
        allowed = self._authorize_and_resolve_scope(
            actor, patient_id=patient_id, action="ai.consult_prep"
        )
        prompt_spec = self._prompts.get_active_prompt("consult_prep")
        context, chunks = gather_permitted_patient_context(
            patient_id=patient_id,
            actor=actor,
            allowed_categories=allowed,
            patient_core=self._patient_core,
            medication_service=self._medication,
            coordination_service=self._coordination,
            condition_registry=self._condition_registry,
            cancer_service=self._cancer,
            diabetes_service=self._diabetes,
            retriever=self._retriever,
            include_condition_case_ids=request.include_condition_case_ids or None,
            query_hint=request.encounter_focus or "consultation prep medications follow-up",
        )
        gw_result = run_consultation_prep(
            context=context,
            encounter_focus=request.encounter_focus,
            language=request.language,
            gateway=self._gateway,
            prompt_spec=prompt_spec,
        )
        validate_no_autonomous_directives(
            [str(gw_result.content)],
            permitted_verbatim_snippets=[c.content_text for c in chunks],
        )
        valid_citations, had_unverified = validate_and_filter_citations(
            gw_result.citations,
            permitted_pages_by_doc=self._permitted_doc_pages_with_context(chunks, context),
        )
        ai_status = AIOutputStatus.NEEDS_REVIEW if had_unverified else AIOutputStatus.DRAFT

        row = self._persist_generation(
            patient_id=patient_id,
            actor=actor,
            capability_name="consult_prep",
            model_provider=gw_result.provider,
            model_name=gw_result.model_name,
            prompt_version=prompt_spec.version,
            input_refs={
                "allowed_categories": sorted(c.value for c in allowed),
                "condition_count": len(context.get("condition_summaries", [])),
            },
            output_json=gw_result.content,
            citations=valid_citations,
            ai_status=ai_status,
        )
        return self._to_generation_dto(row, valid_citations)

    def generate_handover_draft(
        self,
        patient_id: UUID,
        request: HandoverDraftRequest,
        *,
        actor: ActorContext,
    ) -> AIGenerationDTO:
        allowed = self._authorize_and_resolve_scope(
            actor, patient_id=patient_id, action="ai.handover_draft"
        )
        prompt_spec = self._prompts.get_active_prompt("handover_draft")
        context, chunks = gather_permitted_patient_context(
            patient_id=patient_id,
            actor=actor,
            allowed_categories=allowed,
            patient_core=self._patient_core,
            medication_service=self._medication,
            coordination_service=self._coordination,
            condition_registry=self._condition_registry,
            cancer_service=self._cancer,
            diabetes_service=self._diabetes,
            retriever=self._retriever,
            query_hint=request.purpose_note or "handover discharge medications follow-up",
        )
        gw_result = run_handover_draft(
            context=context,
            target_specialty=request.target_specialty,
            purpose_note=request.purpose_note,
            language=request.language,
            gateway=self._gateway,
            prompt_spec=prompt_spec,
        )
        validate_no_autonomous_directives(
            [str(gw_result.content)],
            permitted_verbatim_snippets=[c.content_text for c in chunks],
        )
        valid_citations, had_unverified = validate_and_filter_citations(
            gw_result.citations,
            permitted_pages_by_doc=self._permitted_doc_pages_with_context(chunks, context),
        )
        ai_status = AIOutputStatus.NEEDS_REVIEW if had_unverified else AIOutputStatus.DRAFT

        row = self._persist_generation(
            patient_id=patient_id,
            actor=actor,
            capability_name="handover_draft",
            model_provider=gw_result.provider,
            model_name=gw_result.model_name,
            prompt_version=prompt_spec.version,
            input_refs={
                "allowed_categories": sorted(c.value for c in allowed),
                "target_specialty": request.target_specialty,
            },
            output_json=gw_result.content,
            citations=valid_citations,
            ai_status=ai_status,
        )
        return self._to_generation_dto(row, valid_citations)

    def review_ai_output(
        self,
        generation_id: UUID,
        decision: str,
        *,
        actor: ActorContext,
        comment: str | None = None,
    ) -> AIGenerationDTO:
        row = self._db.get(AIGeneration, generation_id)
        if row is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="AI generation record not found.",
            )

        self._authorize_and_resolve_scope(
            actor, patient_id=row.patient_id, action="ai.review"
        )

        if decision not in {AIOutputStatus.APPROVED.value, AIOutputStatus.REJECTED.value}:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Decision must be 'approved' or 'rejected'.",
            )

        if row.ai_status not in {AIOutputStatus.DRAFT.value, AIOutputStatus.NEEDS_REVIEW.value}:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message=f"Cannot review AI output in '{row.ai_status}' status.",
            )

        row.ai_status = decision
        row.reviewed_by_user_id = actor.user_id
        row.reviewed_at = utc_now()
        row.review_comment = comment
        self._db.flush()

        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=row.patient_id,
                action="ai.output.review",
                resource_type="ai_generation",
                resource_id=str(row.id),
                purpose=actor.purpose,
                outcome=AuditOutcome.ALLOWED,
                request_id=actor.request_id,
                metadata_json={"decision": decision},
            )
        )
        self._event_bus.publish(
            DomainEvent(
                event_name="AIOutputReviewed",
                producer_module="ai",
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=row.patient_id,
                correlation_id=actor.request_id,
                payload={
                    "generation_id": str(row.id),
                    "capability_name": row.capability_name,
                    "ai_status": row.ai_status,
                    "reviewer_user_id": str(actor.user_id),
                },
            )
        )
        citations = [CitationDTO.model_validate(c) for c in (row.citations_json or [])]
        return self._to_generation_dto(row, citations)

    def detect_coordination_flags(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
    ) -> list[CoordinationFlagDTO]:
        return self.get_coordination_flags_report(patient_id, actor=actor).flags

    def get_coordination_flags_report(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
    ) -> CoordinationFlagsResponseDTO:
        allowed = self._authorize_and_resolve_scope(
            actor, patient_id=patient_id, action="ai.coordination_flags"
        )
        prompt_spec = self._prompts.get_active_prompt("coord_flags")
        flags, citations = detect_coordination_flags_for_patient(
            patient_id=patient_id,
            actor=actor,
            allowed_categories=allowed,
            coordination_service=self._coordination,
            medication_service=self._medication,
            retriever=self._retriever,
        )
        row = self._persist_generation(
            patient_id=patient_id,
            actor=actor,
            capability_name="coord_flags",
            model_provider=self._gateway.provider_name,
            model_name=self._gateway.model_name,
            prompt_version=prompt_spec.version,
            input_refs={"allowed_categories": sorted(c.value for c in allowed)},
            output_json={"flags": [f.model_dump(mode="json") for f in flags]},
            citations=citations,
            ai_status=AIOutputStatus.DRAFT,
        )
        return CoordinationFlagsResponseDTO(
            generation_id=row.id,
            patient_id=patient_id,
            ai_status=AIOutputStatus.DRAFT,
            is_draft=True,
            draft_banner=AI_DRAFT_BANNER,
            flags=flags,
            model_provider=self._gateway.provider_name,
            model_name=self._gateway.model_name,
            prompt_version=prompt_spec.version,
            created_at=row.created_at,
        )

    @staticmethod
    def _to_generation_dto(row: AIGeneration, citations: list[CitationDTO]) -> AIGenerationDTO:
        status = AIOutputStatus(row.ai_status)
        return AIGenerationDTO(
            generation_id=row.id,
            patient_id=row.patient_id,
            capability_name=row.capability_name,
            model_provider=row.model_provider,
            model_name=row.model_name,
            prompt_version=row.prompt_version,
            ai_status=status,
            is_draft=status in {AIOutputStatus.DRAFT, AIOutputStatus.NEEDS_REVIEW},
            draft_banner=AI_DRAFT_BANNER,
            output=row.output_json,
            citations=citations,
            uncertainty_note=row.output_json.get("uncertainty_note"),
            reviewed_by_user_id=row.reviewed_by_user_id,
            reviewed_at=row.reviewed_at,
            review_comment=row.review_comment,
            created_at=row.created_at,
        )
