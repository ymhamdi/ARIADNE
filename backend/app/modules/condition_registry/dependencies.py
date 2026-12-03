"""FastAPI dependencies for the `condition_registry` module."""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.dependencies import (
    get_audit_service,
    get_event_bus_dep,
    get_org_service,
    get_policy_engine,
)
from app.events.bus import EventBusProtocol
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.condition_registry.service import ConditionRegistryService
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.modules.patient_core.service import PatientCoreService
from app.security.interfaces import PolicyEngineProtocol


def get_condition_registry_service(
    db: Session = Depends(get_db),
    policy: PolicyEngineProtocol = Depends(get_policy_engine),
    audit: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
) -> ConditionRegistryService:
    patient_core: PatientCoreServiceProtocol = PatientCoreService(
        db,
        audit_service=audit,
        event_bus=event_bus,
        org_service=org_service,
    )
    return ConditionRegistryService(
        db,
        policy=policy,
        audit=audit,
        event_bus=event_bus,
        patient_core=patient_core,
    )
