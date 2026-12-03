"""FastAPI dependency providers for `caregivers`."""

from collections.abc import AsyncGenerator

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.dependencies import get_audit_service, get_event_bus_dep, get_org_service
from app.events.bus import EventBusProtocol
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.caregivers.events import use_caregivers_event_session
from app.modules.caregivers.service import CaregiverService
from app.modules.coordination.dependencies import get_coordination_service
from app.modules.coordination.interfaces import CoordinationServiceProtocol
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.modules.patient_core.service import PatientCoreService
from app.security.interfaces import ConsentServiceProtocol, PolicyEngineProtocol
from app.security.policy import PolicyEngine
from app.security.service import ConsentService


async def bind_caregivers_event_session(
    db: Session = Depends(get_db),
) -> AsyncGenerator[None, None]:
    """Bind active request DB session for synchronous `caregivers` event handlers."""
    with use_caregivers_event_session(db):
        yield


def get_caregivers_patient_core_service(
    db: Session = Depends(get_db),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
) -> PatientCoreServiceProtocol:
    """Construct `PatientCoreService` scoped to the current request session."""
    return PatientCoreService(
        db,
        audit_service=audit_service,
        event_bus=event_bus,
        org_service=org_service,
    )


def get_caregivers_policy_engine(
    db: Session = Depends(get_db),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    patient_core: PatientCoreServiceProtocol = Depends(get_caregivers_patient_core_service),
) -> PolicyEngineProtocol:
    """Construct `PolicyEngine` wired to real `patient_core` ownership resolution."""
    return PolicyEngine(
        db,
        org_service=org_service,
        audit_service=audit_service,
        patient_owner_resolver=patient_core.get_patient_owner_user_id,
    )


def get_caregivers_consent_service(
    db: Session = Depends(get_db),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
    patient_core: PatientCoreServiceProtocol = Depends(get_caregivers_patient_core_service),
) -> ConsentServiceProtocol:
    """Construct `ConsentService` wired to real `patient_core` ownership resolution."""
    return ConsentService(
        db,
        audit_service=audit_service,
        event_bus=event_bus,
        patient_owner_resolver=patient_core.get_patient_owner_user_id,
    )


def get_caregiver_service(
    db: Session = Depends(get_db),
    policy: PolicyEngineProtocol = Depends(get_caregivers_policy_engine),
    consent_service: ConsentServiceProtocol = Depends(get_caregivers_consent_service),
    patient_core: PatientCoreServiceProtocol = Depends(get_caregivers_patient_core_service),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    coordination_service: CoordinationServiceProtocol = Depends(get_coordination_service),
    _event_session: None = Depends(bind_caregivers_event_session),
) -> CaregiverService:
    """Construct `CaregiverService` scoped to the current request session."""
    return CaregiverService(
        db,
        policy=policy,
        consent_service=consent_service,
        patient_core=patient_core,
        audit_service=audit_service,
        coordination_service=coordination_service,
    )
