"""Diabetes module (Owned by Member 7 — Phase 3)."""

from app.modules.diabetes.interfaces import DiabetesServiceProtocol
from app.modules.diabetes.router import router
from app.modules.diabetes.service import DiabetesService

__all__ = ["DiabetesService", "DiabetesServiceProtocol", "router"]
