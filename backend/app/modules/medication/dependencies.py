"""FastAPI dependency providers for `medication`."""

from collections.abc import AsyncGenerator

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.dependencies import get_audit_service, get_event_bus_dep, get_org_service
from app.events.bus import EventBusProtocol
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.medication.events import use_medication_event_session
from app.modules.medication.service import MedicationService
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.dependencies import (
    bind_patient_core_event_session,
    get_patient_core_service,
)
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.security.interfaces import PolicyEngineProtocol
from app.security.policy import PolicyEngine


async def bind_medication_event_session(
    db: Session = Depends(get_db),
) -> AsyncGenerator[None, None]:
    """Bind the active request session for synchronous `medication` domain events."""
    with use_medication_event_session(db):
        yield


def get_medication_service(
    db: Session = Depends(get_db),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    patient_core_service: PatientCoreServiceProtocol = Depends(get_patient_core_service),
    _pc_event_session: None = Depends(bind_patient_core_event_session),
    _med_event_session: None = Depends(bind_medication_event_session),
) -> MedicationService:
    """Construct `MedicationService` wired to org and patient_core interfaces."""
    return MedicationService(
        db,
        audit_service=audit_service,
        event_bus=event_bus,
        org_service=org_service,
        patient_core_service=patient_core_service,
    )


def get_medication_policy_engine(
    db: Session = Depends(get_db),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    patient_core_service: PatientCoreServiceProtocol = Depends(get_patient_core_service),
) -> PolicyEngineProtocol:
    """Construct `PolicyEngine` wired to `patient_core` ownership resolution."""
    return PolicyEngine(
        db,
        org_service=org_service,
        audit_service=audit_service,
        patient_owner_resolver=patient_core_service.get_patient_owner_user_id,
    )
