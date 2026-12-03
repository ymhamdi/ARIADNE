"""FastAPI dependency providers for the Care Coordination module.

Patient Core is now the REAL Member 2 service (`PatientCoreAdapter`), and the PolicyEngine
resolves "who owns this patient" through the same port, so a patient whose `patient_id` differs
from their `user_id` can reach their own tasks. Tests swap in `MockPatientCoreService` by
overriding `get_patient_core`; the PolicyEngine follows automatically.

Why a module-local PolicyEngine? `core.dependencies.get_policy_engine` falls back to treating
`patient_id` as the owner when Patient Core has no record; here an unknown patient has no owner,
so nobody can act as the "owner" of a record that does not exist. If the core resolver adopts
the same rule, `get_coordination_policy_engine` can be replaced by `get_policy_engine`.
"""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.dependencies import get_audit_service, get_event_bus_dep, get_org_service
from app.events.bus import EventBusProtocol
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.coordination.adapters import PatientCoreAdapter
from app.modules.coordination.ports import PatientCorePort
from app.modules.coordination.service import CoordinationService
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.modules.patient_core.service import PatientCoreService
from app.security.interfaces import PolicyEngineProtocol
from app.security.policy import PolicyEngine


def get_patient_core_service(
    db: Session = Depends(get_db),
    audit: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
) -> PatientCoreServiceProtocol:
    """Member 2's real PatientCoreService bound to this request's session."""
    return PatientCoreService(db, audit_service=audit, event_bus=event_bus, org_service=org_service)


def get_patient_core(
    service: PatientCoreServiceProtocol = Depends(get_patient_core_service),
) -> PatientCorePort:
    return PatientCoreAdapter(service)


def get_coordination_policy_engine(
    db: Session = Depends(get_db),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    audit: AuditServiceProtocol = Depends(get_audit_service),
    patient_core: PatientCorePort = Depends(get_patient_core),
) -> PolicyEngineProtocol:
    """PolicyEngine whose patient-owner lookup goes through the Patient Core port."""
    return PolicyEngine(
        db,
        org_service=org_service,
        audit_service=audit,
        patient_owner_resolver=patient_core.get_patient_user_id,
    )


def get_coordination_service(
    db: Session = Depends(get_db),
    patient_core: PatientCorePort = Depends(get_patient_core),
    policy: PolicyEngineProtocol = Depends(get_coordination_policy_engine),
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
