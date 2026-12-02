"""Protocol definitions for WaselCare's LLM and embedding gateway."""

from typing import Any, Protocol
from uuid import UUID

from pydantic import Field

from app.ai.schemas import CitationDTO
from app.shared.schemas import BaseDTO


class GatewayGenerationResult(BaseDTO):
    """Normalized response returned by any ModelGateway implementation."""

    content: dict[str, Any]
    citations: list[CitationDTO] = Field(default_factory=list)
    provider: str
    model_name: str
    latency_ms: int = Field(default=0, ge=0)
    token_usage: dict[str, int] = Field(default_factory=dict)


class ModelGatewayProtocol(Protocol):
    """Decouples AI capabilities from underlying model vendors (mock/gemini/openai/ollama)."""

    @property
    def provider_name(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    def generate_structured(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_context: dict[str, Any],
        output_schema_name: str,
    ) -> GatewayGenerationResult:
        """Generate a schema-constrained JSON object grounded in permitted_context."""

    def generate_cited(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_chunks: list[dict[str, Any]],
        permitted_context: dict[str, Any] | None = None,
        patient_id: UUID | None = None,
    ) -> GatewayGenerationResult:
        """Generate a response with explicit source citations restricted to permitted_chunks."""

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Return fixed-dimension embedding vectors for indexing or similarity search."""
