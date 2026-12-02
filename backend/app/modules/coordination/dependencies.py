"""FastAPI dependency providers for the Care Coordination module.

`get_patient_core` returns a MOCK_ADAPTER (see `coordination/mocks.py`) until Member 2 merges
`PatientCoreService`. In Phase 4 swap that single provider for an adapter over the real
interface; nothing else changes.
"""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.dependencies import get_audit_service, get_event_bus_dep, get_policy_engine
from app.events.bus import EventBusProtocol
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.coordination.mocks import get_mock_patient_core
from app.modules.coordination.ports import PatientCorePort
from app.modules.coordination.service import CoordinationService
from app.security.interfaces import PolicyEngineProtocol


def get_patient_core() -> PatientCorePort:
    """MOCK_ADAPTER until Member 2's `PatientCoreService` is merged."""
    return get_mock_patient_core()


def get_coordination_service(
    db: Session = Depends(get_db),
    patient_core: PatientCorePort = Depends(get_patient_core),
    policy: PolicyEngineProtocol = Depends(get_policy_engine),
    audit: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
) -> CoordinationService:
    return CoordinationService(
        db,
        patient_core=patient_core,
        policy=policy,
        audit=audit,
        event_bus=event_bus,
    )
