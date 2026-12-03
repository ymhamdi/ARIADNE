"""Top-level API v1 router aggregator (Owned by Member 1)."""

from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.router import router as ai_router
from app.core.config import get_settings
from app.core.db import check_database_health, get_db
from app.modules.audit.router import router as audit_router
from app.modules.cancer.router import router as cancer_router
from app.modules.caregivers.events import use_caregivers_event_session
from app.modules.caregivers.router import router as caregivers_router
from app.modules.condition_registry.router import router as condition_registry_router
from app.modules.coordination.router import router as coordination_router
from app.modules.diabetes.router import router as diabetes_router
from app.modules.documents.router import router as documents_router
from app.modules.medication.events import use_medication_event_session
from app.modules.medication.router import router as medication_router
from app.modules.organizations.router import router as organizations_router
from app.modules.patient_core.events import use_patient_core_event_session
from app.modules.patient_core.router import router as patient_core_router
from app.modules.workspaces.router import router as workspaces_router
from app.security.router import router as security_router
from app.shared.schemas import HealthResponse
from app.shared.time import utc_now


async def bind_request_event_session(
    db: Session = Depends(get_db),
) -> AsyncGenerator[None, None]:
    """Bind the active request DB session for synchronous in-process EventBus handlers."""
    with (
        use_patient_core_event_session(db),
        use_medication_event_session(db),
        use_caregivers_event_session(db),
    ):
        yield


api_v1_router = APIRouter(dependencies=[Depends(bind_request_event_session)])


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

# Phase 3/4 Integrated Module routers
api_v1_router.include_router(condition_registry_router)  # Member 1
api_v1_router.include_router(patient_core_router)  # Member 2
api_v1_router.include_router(documents_router)  # Member 2
api_v1_router.include_router(medication_router)  # Member 2
api_v1_router.include_router(caregivers_router)  # Member 2
api_v1_router.include_router(coordination_router)  # Member 4
api_v1_router.include_router(workspaces_router)  # Member 4
api_v1_router.include_router(cancer_router)  # Member 5
api_v1_router.include_router(ai_router)  # Member 6
api_v1_router.include_router(diabetes_router)  # Member 7
