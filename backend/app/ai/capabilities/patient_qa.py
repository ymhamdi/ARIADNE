"""Patient / Caregiver / Clinician RAG Q&A capability."""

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
) -> tuple[GatewayGenerationResult, list[RetrievedChunkDTO]]:
    """Retrieve permitted chunks for patient_id and generate a cited Q&A draft."""
    chunks = retriever.retrieve(
        patient_id=patient_id,
        allowed_categories=allowed_categories,
        query=request.question,
        top_k=request.top_k,
    )
    chunk_dicts = [c.model_dump(mode="json") for c in chunks]
    allowed_list = [c.value for c in sorted(allowed_categories, key=lambda x: x.value)]
    result = gateway.generate_cited(
        capability_name="patient_qa",
        system_prompt=prompt_spec.system_guardrails,
        user_prompt=f"[Language={request.language}] {request.question}",
        permitted_chunks=chunk_dicts,
        permitted_context={"allowed_categories": allowed_list},
        patient_id=patient_id,
    )
    return result, chunks
