"""FastAPI dependency providers for the Cancer module.

`get_condition_registry` and `get_patient_core` currently return MOCK_ADAPTERs (see
`cancer/mocks.py`) because Members 1 and 2 have not merged those services yet. In Phase 4 swap
these two providers for adapters over the real `interfaces.py` services; nothing else changes.
"""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.dependencies import get_audit_service, get_event_bus_dep, get_policy_engine
from app.events.bus import EventBusProtocol
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.cancer.mocks import get_mock_condition_registry, get_mock_patient_core
from app.modules.cancer.ports import ConditionRegistryPort, PatientCorePort
from app.modules.cancer.service import CancerService
from app.security.interfaces import PolicyEngineProtocol


def get_condition_registry() -> ConditionRegistryPort:
    """MOCK_ADAPTER until Member 1's `ConditionRegistryService` is merged."""
    return get_mock_condition_registry()


def get_patient_core() -> PatientCorePort:
    """MOCK_ADAPTER until Member 2's `PatientCoreService` is merged."""
    return get_mock_patient_core()


def get_cancer_service(
    db: Session = Depends(get_db),
    registry: ConditionRegistryPort = Depends(get_condition_registry),
    patient_core: PatientCorePort = Depends(get_patient_core),
    policy: PolicyEngineProtocol = Depends(get_policy_engine),
    audit: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
) -> CancerService:
    return CancerService(
        db,
        registry=registry,
        patient_core=patient_core,
        policy=policy,
        audit=audit,
        event_bus=event_bus,
    )
