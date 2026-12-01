"""Top-level API v1 router aggregator (Owned by Member 1)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import check_database_health, get_db
from app.modules.audit.router import router as audit_router
from app.modules.organizations.router import router as organizations_router
from app.security.router import router as security_router
from app.shared.schemas import HealthResponse
from app.shared.time import utc_now

api_v1_router = APIRouter()


@api_v1_router.get("/health", response_model=HealthResponse, tags=["platform"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Liveness and database readiness probe."""
    settings = get_settings()
    db_status = "ok" if check_database_health(db) else "degraded"
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        database=db_status,
        timestamp=utc_now(),
    )


# Phase 2 Platform & IAM routers (Member 1)
api_v1_router.include_router(security_router)
api_v1_router.include_router(organizations_router)
api_v1_router.include_router(audit_router)

# Phase 3 Module router registration points (wired via PR with Member 1):
# - Member 1: condition_registry
# - Member 2: patient_core, documents, medication, caregivers
# - Member 4: coordination, workspaces
# - Member 5: cancer
# - Member 6: ai_assistant
# - Member 7: diabetes
