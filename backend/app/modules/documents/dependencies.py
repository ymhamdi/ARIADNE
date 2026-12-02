"""FastAPI dependency providers for `documents`."""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.dependencies import get_audit_service, get_event_bus_dep, get_org_service
from app.events.bus import EventBusProtocol
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.documents.service import DocumentVaultService
from app.modules.documents.storage import LocalPrivateObjectStorage, ObjectStorageProtocol
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.dependencies import (
    bind_patient_core_event_session,
    get_patient_core_service,
)
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.security.interfaces import PolicyEngineProtocol
from app.security.policy import PolicyEngine


def get_document_storage() -> ObjectStorageProtocol:
    """Return configured private object storage backend."""
    return LocalPrivateObjectStorage()


def get_documents_service(
    db: Session = Depends(get_db),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
    storage: ObjectStorageProtocol = Depends(get_document_storage),
    patient_core_service: PatientCoreServiceProtocol = Depends(get_patient_core_service),
    _event_session: None = Depends(bind_patient_core_event_session),
) -> DocumentVaultService:
    """Construct `DocumentVaultService` wired to `patient_core` existence check."""
    return DocumentVaultService(
        db,
        audit_service=audit_service,
        event_bus=event_bus,
        storage=storage,
        patient_exists_checker=patient_core_service.patient_exists,
    )


def get_documents_policy_engine(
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
