"""Model Gateway abstraction supporting offline mock and live LLM/embedding providers."""

from app.ai.gateway.interfaces import GatewayGenerationResult, ModelGatewayProtocol
from app.ai.gateway.providers import (
    GeminiModelGateway,
    MockModelGateway,
    OllamaModelGateway,
    OpenAIModelGateway,
    get_model_gateway,
)

__all__ = [
    "GatewayGenerationResult",
    "GeminiModelGateway",
    "MockModelGateway",
    "ModelGatewayProtocol",
    "OllamaModelGateway",
    "OpenAIModelGateway",
    "get_model_gateway",
]
