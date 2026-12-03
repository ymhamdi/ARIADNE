"""Plain-language explanation capability for clinical notes or document excerpts."""

from uuid import UUID

from app.ai.gateway.interfaces import GatewayGenerationResult, ModelGatewayProtocol
from app.ai.rag.retriever import PermissionFilteredRetriever
from app.ai.registry.prompts import PromptTemplateSpec
from app.ai.schemas import CitationDTO, PlainExplainRequest, RetrievedChunkDTO
from app.shared.enums import DataCategory


def run_plain_explain(
    *,
    patient_id: UUID,
    request: PlainExplainRequest,
    allowed_categories: set[DataCategory],
    retriever: PermissionFilteredRetriever,
    gateway: ModelGatewayProtocol,
    prompt_spec: PromptTemplateSpec,
) -> tuple[GatewayGenerationResult, list[RetrievedChunkDTO]]:
    """Translate permitted document chunks or provided clinical text into plain language."""
    retrieved: list[RetrievedChunkDTO] = []
    source_text = (request.source_text or "").strip()
    citations: list[CitationDTO] = []

    if request.document_id is not None:
        retrieved = retriever.retrieve(
            patient_id=patient_id,
            allowed_categories=allowed_categories,
            query=source_text or "summary diagnosis medications follow up",
            top_k=4,
            document_id=request.document_id,
        )
        if request.page_number is not None:
            page_filtered = [c for c in retrieved if c.page_number == request.page_number]
            if page_filtered:
                retrieved = page_filtered
        if not source_text and retrieved:
            source_text = "\n".join(c.content_text for c in retrieved)
        citations = [
            CitationDTO(
                document_id=c.document_id,
                page_number=c.page_number,
                section=c.section_label,
                text_span=c.content_text[:200],
                source_id=c.chunk_id,
                data_category=c.data_category,
            )
            for c in retrieved
        ]

    result = gateway.generate_structured(
        capability_name="plain_explain",
        system_prompt=prompt_spec.system_guardrails,
        user_prompt=f"Explain in plain {request.language} without medical directives.",
        permitted_context={
            "source_text": source_text,
            "citations": [c.model_dump(mode="json") for c in citations],
        },
        output_schema_name=prompt_spec.output_schema_ref,
    )
    return result, retrieved
