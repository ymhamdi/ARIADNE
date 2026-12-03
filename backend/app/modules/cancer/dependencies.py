"""FastAPI dependency providers for the Cancer module.

Wires `ConditionRegistryAdapter` and `PatientCoreAdapter` over Member 1's
`ConditionRegistryService` and Member 2's `PatientCoreService`. Isolated unit/RBAC tests
override `get_condition_registry` and `get_patient_core` with local mocks.
"""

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
from app.modules.cancer.ports import (
    ConditionRegistryAdapter,
    ConditionRegistryPort,
    PatientCoreAdapter,
    PatientCorePort,
)
from app.modules.cancer.service import CancerService
from app.modules.condition_registry.dependencies import get_condition_registry_service
from app.modules.condition_registry.interfaces import ConditionRegistryServiceProtocol
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.dependencies import get_patient_core_service
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.security.interfaces import PolicyEngineProtocol


def get_condition_registry(
    registry: ConditionRegistryServiceProtocol = Depends(get_condition_registry_service),
) -> ConditionRegistryPort:
    return ConditionRegistryAdapter(registry)


def get_patient_core(
    patient_core: PatientCoreServiceProtocol = Depends(get_patient_core_service),
) -> PatientCorePort:
    return PatientCoreAdapter(patient_core)


def get_cancer_service(
    db: Session = Depends(get_db),
    registry: ConditionRegistryPort = Depends(get_condition_registry),
    patient_core: PatientCorePort = Depends(get_patient_core),
    policy: PolicyEngineProtocol = Depends(get_policy_engine),
    audit: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
    _org_service: OrganizationServiceProtocol = Depends(get_org_service),
) -> CancerService:
    return CancerService(
        db,
        registry=registry,
        patient_core=patient_core,
        policy=policy,
        audit=audit,
        event_bus=event_bus,
    )
