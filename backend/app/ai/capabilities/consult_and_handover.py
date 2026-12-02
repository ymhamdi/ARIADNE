"""Condition-aware consultation preparation & handover draft builders."""

from typing import Any
from uuid import UUID

from app.ai.adapters.interfaces import (
    CancerServiceProtocol,
    ConditionRegistryServiceProtocol,
    CoordinationServiceProtocol,
    DiabetesServiceProtocol,
    MedicationServiceProtocol,
    PatientCoreServiceProtocol,
)
from app.ai.gateway.interfaces import GatewayGenerationResult, ModelGatewayProtocol
from app.ai.rag.retriever import PermissionFilteredRetriever
from app.ai.registry.prompts import PromptTemplateSpec
from app.ai.schemas import CitationDTO, RetrievedChunkDTO
from app.shared.enums import ConditionModuleType, DataCategory
from app.shared.schemas import ActorContext


def gather_permitted_patient_context(
    *,
    patient_id: UUID,
    actor: ActorContext,
    allowed_categories: set[DataCategory],
    patient_core: PatientCoreServiceProtocol,
    medication_service: MedicationServiceProtocol,
    coordination_service: CoordinationServiceProtocol,
    condition_registry: ConditionRegistryServiceProtocol,
    cancer_service: CancerServiceProtocol,
    diabetes_service: DiabetesServiceProtocol,
    retriever: PermissionFilteredRetriever,
    include_condition_case_ids: list[UUID] | None = None,
    query_hint: str = "summary medications follow-up",
) -> tuple[dict[str, Any], list[RetrievedChunkDTO]]:
    """Aggregate ONLY permitted DTOs and RAG chunks across active patient modules."""
    summary = patient_core.get_patient_summary(
        patient_id,
        allowed_categories=allowed_categories,
        actor=actor,
    )
    medications = medication_service.list_medications(
        patient_id,
        allowed_categories=allowed_categories,
        actor=actor,
    )
    open_tasks = coordination_service.list_open_tasks(
        patient_id,
        allowed_categories=allowed_categories,
        actor=actor,
    )

    condition_summaries: list[dict[str, Any]] = []
    active_cases = condition_registry.list_active_cases(patient_id)
    for case in active_cases:
        if include_condition_case_ids and case.case_id not in include_condition_case_ids:
            continue
        if (
            case.module_type == ConditionModuleType.CANCER
            and DataCategory.CANCER in allowed_categories
        ):
            condition_summaries.append(cancer_service.get_case_summary(case.case_id, actor=actor))
        elif (
            case.module_type == ConditionModuleType.DIABETES
            and DataCategory.DIABETES in allowed_categories
        ):
            condition_summaries.append(diabetes_service.get_case_summary(case.case_id, actor=actor))

    chunks = retriever.retrieve(
        patient_id=patient_id,
        allowed_categories=allowed_categories,
        query=query_hint,
        top_k=5,
    )
    citations = [
        CitationDTO(
            document_id=c.document_id,
            page_number=c.page_number,
            section=c.section_label,
            text_span=c.content_text[:200],
            source_id=c.chunk_id,
            data_category=c.data_category,
        )
        for c in chunks
    ]
    # Also attach citations from source_document_id on permitted medications/allergies
    for allergy in summary.allergies:
        doc_id = allergy.get("source_document_id")
        if doc_id:
            citations.append(
                CitationDTO(
                    document_id=UUID(str(doc_id)),
                    page_number=allergy.get("page_number"),
                    section="Allergies",
                    text_span=f"Allergy: {allergy.get('substance')}",
                    data_category=DataCategory.ALLERGIES,
                )
            )
    for med in medications:
        if med.source_document_id:
            citations.append(
                CitationDTO(
                    document_id=med.source_document_id,
                    page_number=1,
                    section="Medications",
                    text_span=f"{med.drug_name} {med.dose_text or ''}".strip(),
                    source_id=med.medication_id,
                    data_category=DataCategory.MEDICATIONS,
                )
            )

    context = {
        "allowed_categories": sorted(c.value for c in allowed_categories),
        "allergies": summary.allergies,
        "general_conditions": summary.general_conditions,
        "observations": summary.observations,
        "medications": [m.model_dump(mode="json") for m in medications],
        "open_tasks": [t.model_dump(mode="json") for t in open_tasks],
        "condition_summaries": condition_summaries,
        "citations": [c.model_dump(mode="json") for c in citations],
    }
    return context, chunks


def run_consultation_prep(
    *,
    context: dict[str, Any],
    encounter_focus: str | None,
    language: str,
    gateway: ModelGatewayProtocol,
    prompt_spec: PromptTemplateSpec,
) -> GatewayGenerationResult:
    return gateway.generate_structured(
        capability_name="consult_prep",
        system_prompt=prompt_spec.system_guardrails,
        user_prompt=(
            f"Prepare pre-visit consultation draft in {language}. "
            f"Focus: {encounter_focus or 'General multi-condition coordination'}."
        ),
        permitted_context=context,
        output_schema_name=prompt_spec.output_schema_ref,
    )


def run_handover_draft(
    *,
    context: dict[str, Any],
    target_specialty: str | None,
    purpose_note: str | None,
    language: str,
    gateway: ModelGatewayProtocol,
    prompt_spec: PromptTemplateSpec,
) -> GatewayGenerationResult:
    enriched = {
        **context,
        "target_specialty": target_specialty,
        "purpose_note": purpose_note,
    }
    return gateway.generate_structured(
        capability_name="handover_draft",
        system_prompt=prompt_spec.system_guardrails,
        user_prompt=(
            f"Generate clinical handover draft in {language} for "
            f"{target_specialty or 'care team'}."
        ),
        permitted_context=enriched,
        output_schema_name=prompt_spec.output_schema_ref,
    )
