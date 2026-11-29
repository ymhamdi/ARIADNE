"""Router stub - owned by the Backend records workstream (see docs/ARCHITECTURE.md section 11)."""

from fastapi import APIRouter

router = APIRouter(prefix="/consultations", tags=["consultations"])
