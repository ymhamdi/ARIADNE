"""FastAPI routes for viewing patient-scoped audit history."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_actor_context, get_audit_service, get_policy_engine
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventDTO
from app.security.interfaces import PolicyEngineProtocol
from app.shared.enums import AccessPurpose, ActorRole
from app.shared.schemas import ActorContext, PaginatedResponse

router = APIRouter(tags=["audit"])


@router.get(
    "/patients/{patient_id}/access-history",
    response_model=PaginatedResponse[AuditEventDTO],
)
def get_patient_access_history(
    patient_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    exclude_own: bool = Query(default=False, description="Leave out the caller's own activity"),
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_policy_engine),
    audit_service: AuditServiceProtocol = Depends(get_audit_service),
) -> PaginatedResponse[AuditEventDTO]:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="audit.read",
        categories=set(),
        resource_type="audit_history",
        purpose=(
            AccessPurpose.AUDIT_REVIEW
            if actor.active_role == ActorRole.ADMIN
            else actor.purpose
        ),
        write_audit=False,
    )
    actor_filter = (
        None
        if actor.active_role in {ActorRole.PATIENT, ActorRole.ADMIN}
        else actor.user_id
    )
    items, total = audit_service.list_patient_history(
        patient_id,
        limit=limit,
        offset=offset,
        actor_filter_user_id=actor_filter,
        exclude_actor_user_id=actor.user_id if exclude_own else None,
    )
    return PaginatedResponse[AuditEventDTO](
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total,
    )
