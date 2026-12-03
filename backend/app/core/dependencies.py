"""Central dependency injection composition root for cross-module interfaces."""

from uuid import UUID

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.events.bus import EventBusProtocol, get_event_bus
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.service import AuditService
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.organizations.service import OrganizationService
from app.modules.patient_core.service import PatientCoreService
from app.security.interfaces import (
    ConsentServiceProtocol,
    PolicyEngineProtocol,
    UserDirectoryProtocol,
)
from app.security.policy import PolicyEngine
from app.security.service import AuthService, ConsentService
from app.security.tokens import decode_access_token
from app.shared.enums import AccessPurpose, ActorRole
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext


def get_audit_service(db: Session = Depends(get_db)) -> AuditServiceProtocol:
    return AuditService(db)


def get_org_service(db: Session = Depends(get_db)) -> OrganizationServiceProtocol:
    return OrganizationService(db)


def get_event_bus_dep() -> EventBusProtocol:
    return get_event_bus()


def get_auth_service(
    db: Session = Depends(get_db),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
) -> AuthService:
    return AuthService(db, org_service=org_service)


def get_user_directory(
    auth_service: AuthService = Depends(get_auth_service),
) -> UserDirectoryProtocol:
    return auth_service


def get_policy_engine(
    db: Session = Depends(get_db),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
) -> PolicyEngineProtocol:
    patient_core = PatientCoreService(
        db,
        audit_service=audit_service,
        event_bus=event_bus,
        org_service=org_service,
    )

    def resolve_patient_owner(patient_id: UUID) -> UUID | None:
        if patient_core.patient_exists(patient_id):
            return patient_core.get_patient_owner_user_id(patient_id)
        return patient_id

    return PolicyEngine(
        db,
        org_service=org_service,
        audit_service=audit_service,
        patient_owner_resolver=resolve_patient_owner,
    )


def get_consent_service(
    db: Session = Depends(get_db),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
    event_bus: EventBusProtocol = Depends(get_event_bus_dep),
) -> ConsentServiceProtocol:
    patient_core = PatientCoreService(
        db,
        audit_service=audit_service,
        event_bus=event_bus,
        org_service=org_service,
    )

    def resolve_patient_owner(patient_id: UUID) -> UUID | None:
        if patient_core.patient_exists(patient_id):
            return patient_core.get_patient_owner_user_id(patient_id)
        return patient_id

    return ConsentService(
        db,
        audit_service=audit_service,
        event_bus=event_bus,
        patient_owner_resolver=resolve_patient_owner,
    )


def _default_purpose_for_role(role: ActorRole) -> AccessPurpose:
    mapping = {
        ActorRole.PATIENT: AccessPurpose.SELF_MANAGEMENT,
        ActorRole.CLINICIAN: AccessPurpose.TREATMENT,
        ActorRole.PHARMACIST: AccessPurpose.DISPENSING,
        ActorRole.CAREGIVER: AccessPurpose.CAREGIVER_SUPPORT,
        ActorRole.CLINIC_STAFF: AccessPurpose.CARE_COORDINATION,
        ActorRole.ADMIN: AccessPurpose.AUDIT_REVIEW,
    }
    return mapping.get(role, AccessPurpose.TREATMENT)


def get_actor_context(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_active_role: str | None = Header(default=None, alias="X-Active-Role"),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
    x_access_purpose: str | None = Header(default=None, alias="X-Access-Purpose"),
    auth_service: AuthService = Depends(get_auth_service),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
) -> ActorContext:
    """Gate 1 + Gate 2 dependency: verifies JWT and server-validates active role/org context."""
    request_id = getattr(request.state, "request_id", "req_unknown")

    if not authorization or not authorization.lower().startswith("bearer "):
        raise WaselCareError(
            status_code=401,
            code=ErrorCode.AUTH_TOKEN_MISSING,
            message="Authorization Bearer token is required.",
        )

    token = authorization.split(" ", 1)[1].strip()
    claims = decode_access_token(token)
    try:
        user_id = UUID(str(claims["sub"]))
    except ValueError as exc:
        raise WaselCareError(
            status_code=401,
            code=ErrorCode.AUTH_TOKEN_INVALID,
            message="Invalid subject claim in access token.",
        ) from exc

    me = auth_service.get_me(user_id)

    try:
        active_role = ActorRole(x_active_role) if x_active_role else ActorRole.PATIENT
    except ValueError as exc:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message=f"Unknown X-Active-Role '{x_active_role}'.",
        ) from exc

    org_id: UUID | None = None
    if x_organization_id:
        try:
            org_id = UUID(x_organization_id)
        except ValueError as exc:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Invalid X-Organization-Id UUID.",
            ) from exc

    if active_role in {ActorRole.PATIENT, ActorRole.CAREGIVER} and org_id is not None:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message="Patient and Caregiver roles cannot bind an organization context.",
        )

    if active_role in {ActorRole.CLINICIAN, ActorRole.PHARMACIST, ActorRole.CLINIC_STAFF}:
        if org_id is None:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="X-Organization-Id header is required for organizational roles.",
            )
        if not org_service.has_active_org_membership(me.user.id, org_id, active_role):
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="User does not hold the requested active role in this organization.",
            )

    if active_role == ActorRole.ADMIN:
        has_admin = any(
            m.role == ActorRole.ADMIN and (org_id is None or m.organization_id == org_id)
            for m in me.memberships
        )
        if not has_admin:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="User does not hold an active administrator membership.",
            )

    try:
        purpose = (
            AccessPurpose(x_access_purpose)
            if x_access_purpose
            else _default_purpose_for_role(active_role)
        )
    except ValueError as exc:
        raise WaselCareError(
            status_code=400,
            code=ErrorCode.VALIDATION_ERROR,
            message=f"Invalid X-Access-Purpose '{x_access_purpose}'.",
        ) from exc

    return ActorContext(
        user_id=me.user.id,
        active_role=active_role,
        organization_id=org_id,
        purpose=purpose,
        request_id=request_id,
    )
