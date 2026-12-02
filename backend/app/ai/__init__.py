"""Shared AI Infrastructure, Orchestrator, Document Intelligence, and RAG (Member 6)."""

from app.ai.gateway.providers import get_model_gateway
from app.ai.orchestrator.interfaces import AIOrchestratorProtocol
from app.ai.orchestrator.service import AIOrchestratorService
from app.ai.router import router

__all__ = [
    "AIOrchestratorProtocol",
    "AIOrchestratorService",
    "get_model_gateway",
    "router",
]
