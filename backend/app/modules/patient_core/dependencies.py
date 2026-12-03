"""FastAPI dependency providers for `patient_core`."""

from collections.abc import AsyncGenerator

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.dependencies import get_audit_service, get_event_bus_dep, get_org_service
from app.events.bus import EventBusProtocol
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.events import use_patient_core_event_session
from app.modules.patient_core.service import PatientCoreService
from app.security.interfaces import PolicyEngineProtocol
from app.security.policy import PolicyEngine


async def bind_patient_core_event_session(
    db: Session = Depends(get_db),
) -> AsyncGenerator[None, None]:
    """Bind the active request session for synchronous `patient_core` domain events."""
    with use_patient_core_event_session(db):
        yield


def get_patient_core_service(
    db: Session = Depends(get_db),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    _event_session: None = Depends(bind_patient_core_event_session),
) -> PatientCoreService:
    """Construct `PatientCoreService` scoped to the current request session."""
    return PatientCoreService(
        db,
        audit_service=audit_service,
        event_bus=event_bus,
        org_service=org_service,
    )


def get_patient_core_policy_engine(
    db: Session = Depends(get_db),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    patient_core_service: PatientCoreService = Depends(get_patient_core_service),
) -> PolicyEngineProtocol:
    """Construct `PolicyEngine` wired to real `patient_core` ownership resolution."""
    return PolicyEngine(
        db,
        org_service=org_service,
        audit_service=audit_service,
        patient_owner_resolver=patient_core_service.get_patient_owner_user_id,
    )
