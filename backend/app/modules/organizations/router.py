"""FastAPI routes for organizations, memberships, and care-team relationships."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import (
    get_actor_context,
    get_audit_service,
    get_org_service,
    get_user_directory,
)
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.organizations.schemas import (
    CareTeamAssignmentCreate,
    CareTeamMembershipDTO,
    OrganizationCreate,
    OrganizationDTO,
    OrganizationMembershipCreate,
    OrganizationMembershipDTO,
)
from app.modules.organizations.service import OrganizationService
from app.security.interfaces import UserDirectoryProtocol
from app.shared.enums import ActorRole, AuditOutcome
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext

router = APIRouter(tags=["organizations"])


@router.post("/organizations", response_model=OrganizationDTO, status_code=201)
def create_organization(
    payload: OrganizationCreate,
    actor: ActorContext = Depends(get_actor_context),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
) -> OrganizationDTO:
    if actor.active_role != ActorRole.ADMIN:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message="Only administrators can register organizations.",
        )
    assert isinstance(org_service, OrganizationService)
    return org_service.create_organization(payload)


@router.get("/organizations/{org_id}", response_model=OrganizationDTO)
def get_organization(
    org_id: UUID,
    _actor: ActorContext = Depends(get_actor_context),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
) -> OrganizationDTO:
    org = org_service.get_organization(org_id)
    if org is None:
        raise WaselCareError(
            status_code=404,
            code=ErrorCode.RESOURCE_NOT_FOUND,
            message="Organization not found.",
        )
    return org


@router.get(
    "/organizations/{org_id}/memberships",
    response_model=list[OrganizationMembershipDTO],
)
def list_organization_memberships(
    org_id: UUID,
    role: ActorRole | None = Query(default=None),
    actor: ActorContext = Depends(get_actor_context),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    user_directory: UserDirectoryProtocol = Depends(get_user_directory),
) -> list[OrganizationMembershipDTO]:
    allowed_roles = {
        ActorRole.ADMIN,
        ActorRole.CLINIC_STAFF,
        ActorRole.CLINICIAN,
        ActorRole.PHARMACIST,
    }
    if actor.active_role not in allowed_roles:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message="Active role cannot list organization memberships.",
        )
    if actor.organization_id != org_id:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_SCOPE,
            message="Can only list memberships within your active organization.",
        )
    assert isinstance(org_service, OrganizationService)
    if not org_service.has_active_org_membership(actor.user_id, org_id, actor.active_role):
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_SCOPE,
            message="User is not an active member of this organization.",
        )
    members = org_service.list_org_memberships(org_id, role=role)
    names = user_directory.get_display_names({m.user_id for m in members})
    named = [m.model_copy(update={"display_name": names.get(m.user_id)}) for m in members]
    return sorted(named, key=lambda m: (m.display_name or "").casefold())


@router.post(
    "/organizations/{org_id}/memberships",
    response_model=OrganizationMembershipDTO,
    status_code=201,
)
def add_organization_membership(
    org_id: UUID,
    payload: OrganizationMembershipCreate,
    actor: ActorContext = Depends(get_actor_context),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
) -> OrganizationMembershipDTO:
    if actor.active_role != ActorRole.ADMIN:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message="Only administrators can assign organization memberships.",
        )
    if actor.organization_id is not None and actor.organization_id != org_id:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_SCOPE,
            message="Admin can only manage memberships within their active organization.",
        )
    assert isinstance(org_service, OrganizationService)
    return org_service.add_membership(org_id, payload)


@router.post(
    "/patients/{patient_id}/care-team",
    response_model=CareTeamMembershipDTO,
    status_code=201,
)
def assign_care_team_member(
    patient_id: UUID,
    payload: CareTeamAssignmentCreate,
    actor: ActorContext = Depends(get_actor_context),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
) -> CareTeamMembershipDTO:
    allowed_roles = {ActorRole.ADMIN, ActorRole.CLINIC_STAFF, ActorRole.CLINICIAN}
    if actor.active_role not in allowed_roles:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message="Active role cannot assign care-team relationships.",
        )
    if actor.organization_id is not None and actor.organization_id != payload.organization_id:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_SCOPE,
            message="Cannot assign care-team members for a different organization.",
        )

    assert isinstance(org_service, OrganizationService)
    assignment = org_service.assign_care_team_member(patient_id, payload)
    audit_service.record_event(
        AuditEventCreate(
            actor_user_id=actor.user_id,
            actor_role=actor.active_role,
            organization_id=actor.organization_id,
            patient_id=patient_id,
            action="care_team.assigned",
            resource_type="care_team_membership",
            resource_id=str(assignment.id),
            purpose=actor.purpose,
            outcome=AuditOutcome.ALLOWED,
            request_id=actor.request_id,
        )
    )
    return assignment
