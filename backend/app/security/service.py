"""Authentication and Consent/Grant management services."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.security.models import ConsentRecord, PatientAccessGrant, RefreshToken, User
from app.security.passwords import (
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.security.policy import PatientOwnerResolver, _default_patient_owner_resolver
from app.security.schemas import (
    AccessGrantCreate,
    AccessGrantDTO,
    AuthSessionDTO,
    LoginRequest,
    MeResponseDTO,
    UserDTO,
    UserRegisterRequest,
)
from app.security.tokens import create_access_token
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    AuditOutcome,
    ConsentDecision,
    GrantStatus,
    GrantType,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext
from app.shared.time import ensure_utc, utc_now


class AuthService:
    """Handles user registration, credential verification, and token rotation."""

    def __init__(self, db: Session, *, org_service: OrganizationServiceProtocol) -> None:
        self._db = db
        self._org_service = org_service

    def _build_session(self, user: User) -> AuthSessionDTO:
        settings = get_settings()
        access_token = create_access_token(
            user_id=user.id,
            memberships_version=user.memberships_version,
        )
        raw_refresh = generate_opaque_token()
        token_hash = hash_opaque_token(raw_refresh, settings.token_hash_pepper)
        refresh_row = RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=utc_now() + timedelta(days=settings.refresh_token_expire_days),
        )
        self._db.add(refresh_row)
        self._db.commit()

        memberships = self._org_service.list_user_memberships(user.id)
        return AuthSessionDTO(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in_seconds=settings.access_token_expire_minutes * 60,
            user=UserDTO.model_validate(user),
            memberships=memberships,
        )

    def register(self, payload: UserRegisterRequest) -> AuthSessionDTO:
        filters = []
        if payload.email:
            filters.append(User.email == payload.email.lower().strip())
        if payload.phone:
            filters.append(User.phone == payload.phone.strip())

        existing = self._db.execute(select(User).where(or_(*filters))).scalar_one_or_none()
        if existing is not None:
            raise WaselCareError(
                status_code=409,
                code=ErrorCode.DUPLICATE_RESOURCE,
                message="An account with this email or phone already exists.",
            )

        user = User(
            email=payload.email.lower().strip() if payload.email else None,
            phone=payload.phone.strip() if payload.phone else None,
            password_hash=hash_password(payload.password),
            display_name=payload.display_name.strip(),
        )
        self._db.add(user)
        self._db.commit()
        self._db.refresh(user)
        return self._build_session(user)

    def login(self, payload: LoginRequest) -> AuthSessionDTO:
        ident = payload.email_or_phone.strip()
        stmt = select(User).where(or_(User.email == ident.lower(), User.phone == ident))
        user = self._db.execute(stmt).scalar_one_or_none()
        if user is None or not verify_password(payload.password, user.password_hash):
            raise WaselCareError(
                status_code=401,
                code=ErrorCode.AUTH_TOKEN_INVALID,
                message="Invalid credentials.",
            )
        if user.account_status != "active":
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Account is not active.",
            )
        return self._build_session(user)

    def refresh(self, raw_refresh_token: str) -> AuthSessionDTO:
        settings = get_settings()
        token_hash = hash_opaque_token(raw_refresh_token, settings.token_hash_pepper)
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        token_row = self._db.execute(stmt).scalar_one_or_none()
        now = utc_now()
        if (
            token_row is None
            or token_row.revoked_at is not None
            or ensure_utc(token_row.expires_at) <= now
        ):
            raise WaselCareError(
                status_code=401,
                code=ErrorCode.AUTH_TOKEN_INVALID,
                message="Invalid or expired refresh token.",
            )

        token_row.revoked_at = now
        user = self._db.execute(select(User).where(User.id == token_row.user_id)).scalar_one()
        return self._build_session(user)

    def get_display_names(self, user_ids: set[UUID]) -> dict[UUID, str]:
        """Map each known user ID to its display name."""
        if not user_ids:
            return {}
        rows = self._db.execute(select(User.id, User.display_name).where(User.id.in_(user_ids)))
        return {user_id: display_name for user_id, display_name in rows}

    def get_me(self, user_id: UUID) -> MeResponseDTO:
        user = self._db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
        if user is None or user.account_status != "active":
            raise WaselCareError(
                status_code=401,
                code=ErrorCode.AUTH_TOKEN_INVALID,
                message="Authenticated user not found or inactive.",
            )
        memberships = self._org_service.list_user_memberships(user.id)
        return MeResponseDTO(user=UserDTO.model_validate(user), memberships=memberships)


class ConsentService:
    """Manages PatientAccessGrants, immutable ConsentRecords, and ConsentRevoked events."""

    def __init__(
        self,
        db: Session,
        *,
        audit_service: AuditServiceProtocol,
        event_bus: EventBusProtocol,
        patient_owner_resolver: PatientOwnerResolver | None = None,
    ) -> None:
        self._db = db
        self._audit = audit_service
        self._event_bus = event_bus
        self._resolve_patient_owner = patient_owner_resolver or _default_patient_owner_resolver

    def _assert_patient_owner(self, patient_id: UUID, actor: ActorContext) -> None:
        if (
            actor.active_role != ActorRole.PATIENT
            or self._resolve_patient_owner(patient_id) != actor.user_id
        ):
            self._audit.record_event(
                AuditEventCreate(
                    actor_user_id=actor.user_id,
                    actor_role=actor.active_role,
                    organization_id=actor.organization_id,
                    patient_id=patient_id,
                    action="consent.manage",
                    resource_type="access_grant",
                    purpose=AccessPurpose.SELF_MANAGEMENT,
                    outcome=AuditOutcome.DENIED,
                    request_id=actor.request_id,
                )
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_RELATIONSHIP,
                message="Only the owning patient can manage access grants.",
            )

    def create_grant(
        self,
        patient_id: UUID,
        payload: AccessGrantCreate,
        *,
        actor: ActorContext,
    ) -> AccessGrantDTO:
        self._assert_patient_owner(patient_id, actor)
        now = utc_now()
        grant = PatientAccessGrant(
            patient_id=patient_id,
            grantee_user_id=payload.grantee_user_id,
            grantee_org_id=payload.grantee_org_id,
            grant_type=payload.grant_type.value,
            permitted_actions=payload.permitted_actions,
            data_categories=[cat.value for cat in payload.data_categories],
            purpose=payload.purpose.value,
            valid_from=payload.valid_from or now,
            valid_until=payload.valid_until,
            status=GrantStatus.ACTIVE.value,
            created_by_user_id=actor.user_id,
        )
        self._db.add(grant)
        self._db.flush()

        consent_record = ConsentRecord(
            patient_id=patient_id,
            grant_id=grant.id,
            actor_user_id=actor.user_id,
            decision=ConsentDecision.GRANTED.value,
            scope_snapshot={
                "grant_type": grant.grant_type,
                "permitted_actions": grant.permitted_actions,
                "data_categories": grant.data_categories,
                "purpose": grant.purpose,
                "valid_until": grant.valid_until.isoformat() if grant.valid_until else None,
            },
        )
        self._db.add(consent_record)
        self._db.commit()
        self._db.refresh(grant)

        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=patient_id,
                action="consent.grant_created",
                resource_type="access_grant",
                resource_id=str(grant.id),
                purpose=AccessPurpose.SELF_MANAGEMENT,
                outcome=AuditOutcome.ALLOWED,
                request_id=actor.request_id,
            )
        )
        return AccessGrantDTO.model_validate(grant)

    def revoke_grant(
        self,
        patient_id: UUID,
        grant_id: UUID,
        *,
        actor: ActorContext,
    ) -> AccessGrantDTO:
        self._assert_patient_owner(patient_id, actor)
        stmt = select(PatientAccessGrant).where(
            PatientAccessGrant.id == grant_id,
            PatientAccessGrant.patient_id == patient_id,
        )
        grant = self._db.execute(stmt).scalar_one_or_none()
        if grant is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Access grant not found.",
            )

        now = utc_now()
        grant.status = GrantStatus.REVOKED.value
        grant.revoked_at = now

        consent_record = ConsentRecord(
            patient_id=patient_id,
            grant_id=grant.id,
            actor_user_id=actor.user_id,
            decision=ConsentDecision.REVOKED.value,
            scope_snapshot={
                "grant_type": grant.grant_type,
                "data_categories": grant.data_categories,
                "revoked_at": now.isoformat(),
            },
        )
        self._db.add(consent_record)
        self._db.commit()
        self._db.refresh(grant)

        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=patient_id,
                action="consent.grant_revoked",
                resource_type="access_grant",
                resource_id=str(grant.id),
                purpose=AccessPurpose.SELF_MANAGEMENT,
                outcome=AuditOutcome.ALLOWED,
                request_id=actor.request_id,
            )
        )
        self._event_bus.publish(
            DomainEvent(
                event_name="ConsentRevoked",
                producer_module="security",
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=patient_id,
                correlation_id=actor.request_id,
                payload={
                    "grant_id": str(grant.id),
                    "grantee_user_id": (
                        str(grant.grantee_user_id) if grant.grantee_user_id else None
                    ),
                    "grantee_org_id": (
                        str(grant.grantee_org_id) if grant.grantee_org_id else None
                    ),
                    "grant_type": grant.grant_type,
                },
            )
        )
        return AccessGrantDTO.model_validate(grant)

    def list_patient_grants(
        self,
        patient_id: UUID,
        *,
        active_only: bool = False,
    ) -> list[AccessGrantDTO]:
        stmt = select(PatientAccessGrant).where(PatientAccessGrant.patient_id == patient_id)
        if active_only:
            stmt = stmt.where(PatientAccessGrant.status == GrantStatus.ACTIVE.value)
        stmt = stmt.order_by(PatientAccessGrant.created_at.desc())
        rows = self._db.execute(stmt).scalars().all()
        return [AccessGrantDTO.model_validate(row) for row in rows]

    def list_clinician_share_grants(
        self,
        clinician_user_id: UUID,
        organization_id: UUID,
    ) -> list[AccessGrantDTO]:
        now = utc_now()
        stmt = (
            select(PatientAccessGrant)
            .where(
                PatientAccessGrant.status == GrantStatus.ACTIVE.value,
                or_(
                    (PatientAccessGrant.grant_type == GrantType.CLINICIAN_SHARE.value)
                    & (PatientAccessGrant.grantee_user_id == clinician_user_id),
                    (PatientAccessGrant.grant_type == GrantType.ORGANIZATION_SHARE.value)
                    & (PatientAccessGrant.grantee_org_id == organization_id),
                ),
            )
            .order_by(PatientAccessGrant.created_at.desc())
        )
        rows = self._db.execute(stmt).scalars().all()
        active: list[AccessGrantDTO] = []
        for row in rows:
            if ensure_utc(row.valid_from) > now:
                continue
            if row.valid_until is not None and ensure_utc(row.valid_until) <= now:
                continue
            active.append(AccessGrantDTO.model_validate(row))
        return active
