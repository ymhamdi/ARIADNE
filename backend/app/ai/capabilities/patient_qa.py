"""Patient / Caregiver / Clinician RAG + Structured Record Q&A capability."""

from typing import Any
from uuid import UUID

from app.ai.gateway.interfaces import GatewayGenerationResult, ModelGatewayProtocol
from app.ai.rag.retriever import PermissionFilteredRetriever
from app.ai.registry.prompts import PromptTemplateSpec
from app.ai.schemas import CitedQARequest, RetrievedChunkDTO
from app.shared.enums import DataCategory


def run_patient_qa(
    *,
    patient_id: UUID,
    request: CitedQARequest,
    allowed_categories: set[DataCategory],
    retriever: PermissionFilteredRetriever,
    gateway: ModelGatewayProtocol,
    prompt_spec: PromptTemplateSpec,
    structured_context: dict[str, Any] | None = None,
) -> tuple[GatewayGenerationResult, list[RetrievedChunkDTO]]:
    """Retrieve permitted chunks & permitted condition/core records for cited Q&A."""
    chunks = retriever.retrieve(
        patient_id=patient_id,
        allowed_categories=allowed_categories,
        query=request.question,
        top_k=request.top_k,
    )
    chunk_dicts = [c.model_dump(mode="json") for c in chunks]
    allowed_list = [c.value for c in sorted(allowed_categories, key=lambda x: x.value)]
    permitted_context: dict[str, Any] = {"allowed_categories": allowed_list}
    if structured_context:
        for key in (
            "allergies",
            "general_conditions",
            "observations",
            "medications",
            "open_tasks",
            "condition_summaries",
            "citations",
        ):
            if structured_context.get(key):
                permitted_context[key] = structured_context[key]
    result = gateway.generate_cited(
        capability_name="patient_qa",
        system_prompt=prompt_spec.system_guardrails,
        user_prompt=f"[Language={request.language}] {request.question}",
        permitted_chunks=chunk_dicts,
        permitted_context=permitted_context,
        patient_id=patient_id,
    )
    return result, chunks
