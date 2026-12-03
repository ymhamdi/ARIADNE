"""FastAPI routes for authentication and patient access grants."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import (
    get_actor_context,
    get_auth_service,
    get_consent_service,
    get_policy_engine,
)
from app.security.interfaces import ConsentServiceProtocol, PolicyEngineProtocol
from app.security.schemas import (
    AccessGrantCreate,
    AccessGrantDTO,
    AuthSessionDTO,
    LoginRequest,
    MeResponseDTO,
    RefreshTokenRequest,
    UserRegisterRequest,
)
from app.security.service import AuthService
from app.shared.enums import AccessPurpose, ActorRole
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext

router = APIRouter(tags=["auth", "consent"])


@router.post("/auth/register", response_model=AuthSessionDTO, status_code=201)
def register_user(
    payload: UserRegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthSessionDTO:
    return auth_service.register(payload)


@router.post("/auth/login", response_model=AuthSessionDTO)
def login_user(
    payload: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthSessionDTO:
    return auth_service.login(payload)


@router.post("/auth/refresh", response_model=AuthSessionDTO)
def refresh_tokens(
    payload: RefreshTokenRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthSessionDTO:
    return auth_service.refresh(payload.refresh_token)


@router.get("/auth/me", response_model=MeResponseDTO)
def get_current_user_profile(
    actor: ActorContext = Depends(get_actor_context),
    auth_service: AuthService = Depends(get_auth_service),
) -> MeResponseDTO:
    return auth_service.get_me(actor.user_id)


@router.post("/patients/{patient_id}/access-grants", response_model=AccessGrantDTO, status_code=201)
def create_access_grant(
    patient_id: UUID,
    payload: AccessGrantCreate,
    actor: ActorContext = Depends(get_actor_context),
    consent_service: ConsentServiceProtocol = Depends(get_consent_service),
) -> AccessGrantDTO:
    return consent_service.create_grant(patient_id, payload, actor=actor)


@router.get("/patients/{patient_id}/access-grants", response_model=list[AccessGrantDTO])
def list_access_grants(
    patient_id: UUID,
    active_only: bool = Query(default=False),
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_policy_engine),
    consent_service: ConsentServiceProtocol = Depends(get_consent_service),
) -> list[AccessGrantDTO]:
    if actor.active_role != ActorRole.PATIENT:
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message="Only the patient owner can inspect all issued access grants.",
        )
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="consent.list",
        categories=set(),
        resource_type="access_grant",
        purpose=AccessPurpose.SELF_MANAGEMENT,
    )
    return consent_service.list_patient_grants(patient_id, active_only=active_only)


@router.delete("/patients/{patient_id}/access-grants/{grant_id}", response_model=AccessGrantDTO)
def revoke_access_grant(
    patient_id: UUID,
    grant_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    consent_service: ConsentServiceProtocol = Depends(get_consent_service),
) -> AccessGrantDTO:
    return consent_service.revoke_grant(patient_id, grant_id, actor=actor)
