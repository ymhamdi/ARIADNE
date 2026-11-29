"""Router stub - owned by the Backend core workstream (see docs/ARCHITECTURE.md section 11)."""

from fastapi import APIRouter

router = APIRouter(prefix="/directory", tags=["directory"])
