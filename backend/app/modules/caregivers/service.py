"""Service layer for `caregivers` invitations, acceptance, and delegated views."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.caregivers.models import CaregiverInvitation
from app.modules.caregivers.schemas import (
    CaregiverInvitationAcceptResponseDTO,
    CaregiverInvitationCreate,
    CaregiverInvitationCreatedDTO,
    CaregiverInvitationDTO,
    CaregiverInvitationStatus,
    CaregiverPatientLinkDTO,
    CaregiverPatientSummaryDTO,
)
from app.modules.coordination.interfaces import CoordinationServiceProtocol
from app.modules.coordination.schemas import AppointmentDTO, CareTaskDTO
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.security.interfaces import ConsentServiceProtocol, PolicyEngineProtocol
from app.security.passwords import generate_opaque_token, hash_opaque_token
from app.security.schemas import AccessGrantCreate
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    AuditOutcome,
    DataCategory,
    GrantStatus,
    GrantType,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext
from app.shared.time import ensure_utc, utc_now

_FORBIDDEN_WILDCARD_TOKENS = frozenset(
    {"*", "*.*", "all", "full_access", "full-access", "fullaccess", "admin", "superuser"}
)

_PATIENT_CORE_SUMMARY_CATEGORIES = frozenset(
    {
        DataCategory.PROFILE,
        DataCategory.ALLERGIES,
        DataCategory.GENERAL_CONDITIONS,
        DataCategory.OBSERVATIONS,
        DataCategory.ENCOUNTERS,
    }
)

_PREFERRED_SUMMARY_ACTIONS = (
    "caregiver.summary.read",
    "patient.summary.read",
    "view_appointments",
    "view_care_tasks",
    "manage_reminders",
    "manage_care_tasks",
    "allergies.read",
    "conditions.read",
    "observations.read",
    "encounters.read",
    "medications.read",
    "prescriptions.read",
    "documents.read",
)

_APPOINTMENT_READ_ACTIONS = frozenset(
    {"view_appointments", "appointments.read", "caregiver.summary.read", "patient.summary.read"}
)

_CARE_TASK_READ_ACTIONS = frozenset(
    {
        "view_care_tasks",
        "manage_care_tasks",
        "manage_reminders",
        "care_tasks.read",
        "caregiver.summary.read",
        "patient.summary.read",
    }
)


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


class CaregiverService:
    """Manages scoped caregiver invitations, acceptance into IAM grants, and delegated views."""

    def __init__(
        self,
        db: Session,
        *,
        policy: PolicyEngineProtocol,
        consent_service: ConsentServiceProtocol,
        patient_core: PatientCoreServiceProtocol,
        audit_service: AuditServiceProtocol,
        coordination_service: CoordinationServiceProtocol | None = None,
    ) -> None:
        self._db = db
        self._policy = policy
        self._consent = consent_service
        self._patient_core = patient_core
        self._audit = audit_service
        self._coordination = coordination_service

    def _record_audit(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        purpose: AccessPurpose | None = None,
        outcome: AuditOutcome = AuditOutcome.ALLOWED,
        metadata_json: dict[str, Any] | None = None,
    ) -> None:
        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=purpose or actor.purpose,
                outcome=outcome,
                request_id=actor.request_id,
                metadata_json=metadata_json,
            )
        )

    def _deny_role(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID | None,
        action: str,
        resource_type: str,
        resource_id: str | None,
        message: str,
    ) -> WaselCareError:
        self._record_audit(
            actor,
            patient_id=patient_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            outcome=AuditOutcome.DENIED,
            metadata_json={"reason": ErrorCode.ACCESS_DENIED_ROLE.value},
        )
        return WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message=message,
            details={"active_role": actor.active_role.value},
        )

    @staticmethod
    def _validate_scopes(
        requested_actions: list[str],
        requested_categories: list[str],
    ) -> tuple[list[str], list[DataCategory]]:
        cleaned_actions: list[str] = []
        for raw_action in requested_actions:
            action = raw_action.strip()
            if not action:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="Caregiver requested_actions must not contain blank entries.",
                )
            lowered = action.lower()
            if lowered in _FORBIDDEN_WILDCARD_TOKENS or "*" in lowered:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message=(
                        "Wildcard or 'full_access' caregiver scopes are prohibited; "
                        "specify explicit permitted actions."
                    ),
                    details={"field": "requested_actions", "invalid_value": action},
                )
            cleaned_actions.append(action)

        cleaned_categories: list[DataCategory] = []
        for raw_cat in requested_categories:
            cat = raw_cat.strip()
            if not cat:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="Caregiver requested_categories must not contain blank entries.",
                )
            lowered = cat.lower()
            if lowered in _FORBIDDEN_WILDCARD_TOKENS or "*" in lowered:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message=(
                        "Wildcard or 'full_access' caregiver scopes are prohibited; "
                        "specify explicit data categories."
                    ),
                    details={"field": "requested_categories", "invalid_value": cat},
                )
            try:
                cleaned_categories.append(DataCategory(cat))
            except ValueError as exc:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"Unknown data category '{cat}'.",
                    details={"field": "requested_categories", "invalid_value": cat},
                ) from exc

        deduped_actions = _dedupe_preserve_order(cleaned_actions)
        deduped_categories = [
            DataCategory(c)
            for c in _dedupe_preserve_order([cat.value for cat in cleaned_categories])
        ]
        return deduped_actions, deduped_categories

    def _expire_stale_pending(self, patient_id: UUID) -> None:
        now = utc_now()
        rows = (
            self._db.execute(
                select(CaregiverInvitation).where(
                    CaregiverInvitation.patient_id == patient_id,
                    CaregiverInvitation.status == "pending",
                )
            )
            .scalars()
            .all()
        )
        changed = False
        for row in rows:
            if ensure_utc(row.expires_at) <= now or (
                row.valid_until is not None and ensure_utc(row.valid_until) <= now
            ):
                row.status = "expired"
                changed = True
        if changed:
            self._db.commit()

    def create_invitation(
        self,
        patient_id: UUID,
        payload: CaregiverInvitationCreate,
        *,
        actor: ActorContext,
    ) -> CaregiverInvitationCreatedDTO:
        if actor.active_role != ActorRole.PATIENT:
            raise self._deny_role(
                actor,
                patient_id=patient_id,
                action="caregiver.invitation.create",
                resource_type="caregiver_invitation",
                resource_id=str(patient_id),
                message="Only the owning patient can create caregiver invitations.",
            )

        self._policy.authorize(
            actor,
            patient_id=patient_id,
            action="caregiver.invitation.create",
            categories=set(),
            resource_type="caregiver_invitation",
            resource_id=str(patient_id),
            purpose=AccessPurpose.SELF_MANAGEMENT,
        )

        if not self._patient_core.patient_exists(patient_id):
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Patient record not found.",
            )

        actions, categories = self._validate_scopes(
            payload.requested_actions,
            payload.requested_categories,
        )

        now = utc_now()
        valid_until: datetime | None = None
        if payload.valid_until is not None:
            valid_until = ensure_utc(payload.valid_until)
            if valid_until <= now:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="valid_until must be in the future.",
                    details={"field": "valid_until"},
                )

        expires_at = now + timedelta(hours=payload.invitation_ttl_hours)
        if valid_until is not None and valid_until < expires_at:
            expires_at = valid_until

        settings = get_settings()
        raw_token = generate_opaque_token()
        token_hash = hash_opaque_token(raw_token, settings.token_hash_pepper)

        invitation = CaregiverInvitation(
            patient_id=patient_id,
            invited_by_user_id=actor.user_id,
            invited_contact=payload.invited_contact.strip(),
            relationship_label=(
                payload.relationship_label.strip() if payload.relationship_label else None
            ),
            token_hash=token_hash,
            requested_actions=actions,
            requested_categories=[cat.value for cat in categories],
            valid_until=valid_until,
            expires_at=expires_at,
            status="pending",
        )
        self._db.add(invitation)
        self._db.commit()
        self._db.refresh(invitation)

        self._record_audit(
            actor,
            patient_id=patient_id,
            action="caregiver.invitation.create",
            resource_type="caregiver_invitation",
            resource_id=str(invitation.id),
            purpose=AccessPurpose.SELF_MANAGEMENT,
            metadata_json={"requested_categories": invitation.requested_categories},
        )
        return CaregiverInvitationCreatedDTO(
            invitation=CaregiverInvitationDTO.model_validate(invitation),
            invitation_token=raw_token,
        )

    def list_invitations(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
        status: CaregiverInvitationStatus | None = None,
    ) -> list[CaregiverInvitationDTO]:
        if actor.active_role != ActorRole.PATIENT:
            raise self._deny_role(
                actor,
                patient_id=patient_id,
                action="caregiver.invitation.list",
                resource_type="caregiver_invitation",
                resource_id=str(patient_id),
                message="Only the owning patient can inspect caregiver invitations.",
            )

        self._policy.authorize(
            actor,
            patient_id=patient_id,
            action="caregiver.invitation.list",
            categories=set(),
            resource_type="caregiver_invitation",
            resource_id=str(patient_id),
            purpose=AccessPurpose.SELF_MANAGEMENT,
        )

        self._expire_stale_pending(patient_id)

        stmt = select(CaregiverInvitation).where(CaregiverInvitation.patient_id == patient_id)
        if status is not None:
            stmt = stmt.where(CaregiverInvitation.status == status)
        stmt = stmt.order_by(CaregiverInvitation.created_at.desc())
        rows = self._db.execute(stmt).scalars().all()
        return [CaregiverInvitationDTO.model_validate(row) for row in rows]

    def revoke_invitation(
        self,
        patient_id: UUID,
        invitation_id: UUID,
        *,
        actor: ActorContext,
    ) -> CaregiverInvitationDTO:
        if actor.active_role != ActorRole.PATIENT:
            raise self._deny_role(
                actor,
                patient_id=patient_id,
                action="caregiver.invitation.revoke",
                resource_type="caregiver_invitation",
                resource_id=str(invitation_id),
                message="Only the owning patient can revoke caregiver invitations.",
            )

        self._policy.authorize(
            actor,
            patient_id=patient_id,
            action="caregiver.invitation.revoke",
            categories=set(),
            resource_type="caregiver_invitation",
            resource_id=str(invitation_id),
            purpose=AccessPurpose.SELF_MANAGEMENT,
        )

        invitation = self._db.execute(
            select(CaregiverInvitation).where(
                CaregiverInvitation.id == invitation_id,
                CaregiverInvitation.patient_id == patient_id,
            )
        ).scalar_one_or_none()
        if invitation is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Caregiver invitation not found.",
            )

        if invitation.grant_id is not None and invitation.status == "accepted":
            self._consent.revoke_grant(patient_id, invitation.grant_id, actor=actor)
            self._db.refresh(invitation)

        if invitation.status != "revoked":
            invitation.status = "revoked"
            invitation.revoked_at = utc_now()
            self._db.commit()
            self._db.refresh(invitation)

        self._record_audit(
            actor,
            patient_id=patient_id,
            action="caregiver.invitation.revoke",
            resource_type="caregiver_invitation",
            resource_id=str(invitation.id),
            purpose=AccessPurpose.SELF_MANAGEMENT,
        )
        return CaregiverInvitationDTO.model_validate(invitation)

    def accept_invitation(
        self,
        raw_token: str,
        *,
        actor: ActorContext,
    ) -> CaregiverInvitationAcceptResponseDTO:
        if actor.active_role not in {ActorRole.CAREGIVER, ActorRole.PATIENT}:
            raise self._deny_role(
                actor,
                patient_id=None,
                action="caregiver.invitation.accept",
                resource_type="caregiver_invitation",
                resource_id=None,
                message="Organizational roles cannot accept personal caregiver invitations.",
            )

        settings = get_settings()
        token_hash = hash_opaque_token(raw_token, settings.token_hash_pepper)
        invitation = self._db.execute(
            select(CaregiverInvitation).where(CaregiverInvitation.token_hash == token_hash)
        ).scalar_one_or_none()
        if invitation is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Invalid caregiver invitation token.",
            )

        now = utc_now()
        if invitation.status == "revoked":
            self._record_audit(
                actor,
                patient_id=invitation.patient_id,
                action="caregiver.invitation.accept",
                resource_type="caregiver_invitation",
                resource_id=str(invitation.id),
                purpose=AccessPurpose.CAREGIVER_SUPPORT,
                outcome=AuditOutcome.DENIED,
                metadata_json={"reason": ErrorCode.CONSENT_REVOKED_OR_EXPIRED.value},
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.CONSENT_REVOKED_OR_EXPIRED,
                message="Caregiver invitation has been revoked.",
            )

        if invitation.status == "accepted":
            self._record_audit(
                actor,
                patient_id=invitation.patient_id,
                action="caregiver.invitation.accept",
                resource_type="caregiver_invitation",
                resource_id=str(invitation.id),
                purpose=AccessPurpose.CAREGIVER_SUPPORT,
                outcome=AuditOutcome.DENIED,
                metadata_json={"reason": ErrorCode.INVALID_STATE_TRANSITION.value},
            )
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message="Caregiver invitation has already been accepted.",
            )

        is_expired = (
            invitation.status == "expired"
            or ensure_utc(invitation.expires_at) <= now
            or (invitation.valid_until is not None and ensure_utc(invitation.valid_until) <= now)
        )
        if is_expired:
            if invitation.status != "expired":
                invitation.status = "expired"
                self._db.commit()
            self._record_audit(
                actor,
                patient_id=invitation.patient_id,
                action="caregiver.invitation.accept",
                resource_type="caregiver_invitation",
                resource_id=str(invitation.id),
                purpose=AccessPurpose.CAREGIVER_SUPPORT,
                outcome=AuditOutcome.DENIED,
                metadata_json={"reason": ErrorCode.CONSENT_REVOKED_OR_EXPIRED.value},
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.CONSENT_REVOKED_OR_EXPIRED,
                message="Caregiver invitation has expired.",
            )

        owner_user_id = self._patient_core.get_patient_owner_user_id(invitation.patient_id)
        if owner_user_id is None or owner_user_id != invitation.invited_by_user_id:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_RELATIONSHIP,
                message="Patient ownership for this caregiver invitation is no longer valid.",
            )
        if actor.user_id == owner_user_id:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Patient owner cannot accept their own caregiver invitation.",
            )

        owner_actor = ActorContext(
            user_id=owner_user_id,
            active_role=ActorRole.PATIENT,
            organization_id=None,
            purpose=AccessPurpose.SELF_MANAGEMENT,
            request_id=actor.request_id,
        )
        grant = self._consent.create_grant(
            invitation.patient_id,
            AccessGrantCreate(
                grantee_user_id=actor.user_id,
                grant_type=GrantType.CAREGIVER_DELEGATION,
                permitted_actions=list(invitation.requested_actions),
                data_categories=[DataCategory(c) for c in invitation.requested_categories],
                purpose=AccessPurpose.CAREGIVER_SUPPORT,
                valid_until=invitation.valid_until,
            ),
            actor=owner_actor,
        )

        invitation.status = "accepted"
        invitation.accepted_by_user_id = actor.user_id
        invitation.accepted_at = utc_now()
        invitation.grant_id = grant.id
        self._db.commit()
        self._db.refresh(invitation)

        self._record_audit(
            actor,
            patient_id=invitation.patient_id,
            action="caregiver.invitation.accept",
            resource_type="caregiver_invitation",
            resource_id=str(invitation.id),
            purpose=AccessPurpose.CAREGIVER_SUPPORT,
            metadata_json={"grant_id": str(grant.id)},
        )
        return CaregiverInvitationAcceptResponseDTO(
            invitation=CaregiverInvitationDTO.model_validate(invitation),
            grant=grant,
        )

    def _resolve_caregiver_summary_action(self, patient_id: UUID, user_id: UUID) -> str:
        """Select a granted read action from active caregiver grants for PolicyEngine check."""
        now = utc_now()
        active_grants = self._consent.list_patient_grants(patient_id, active_only=True)
        granted_actions: set[str] = set()
        for grant in active_grants:
            if (
                grant.grant_type != GrantType.CAREGIVER_DELEGATION
                or grant.grantee_user_id != user_id
                or grant.status != GrantStatus.ACTIVE
            ):
                continue
            if ensure_utc(grant.valid_from) > now:
                continue
            if grant.valid_until is not None and ensure_utc(grant.valid_until) <= now:
                continue
            granted_actions.update(grant.permitted_actions)

        for preferred in _PREFERRED_SUMMARY_ACTIONS:
            if preferred in granted_actions:
                return preferred

        for candidate in sorted(granted_actions):
            if candidate.startswith("view_") or candidate.endswith(".read"):
                return candidate

        return "caregiver.summary.read"

    @staticmethod
    def _filter_core_categories(
        effective_categories: set[DataCategory],
        permitted_actions: set[str],
    ) -> set[DataCategory]:
        core_requested = effective_categories & _PATIENT_CORE_SUMMARY_CATEGORIES
        if not core_requested:
            return set()
        if (
            "caregiver.summary.read" in permitted_actions
            or "patient.summary.read" in permitted_actions
        ):
            return core_requested

        action_map: dict[DataCategory, set[str]] = {
            DataCategory.PROFILE: {"profile.read", "view_profile"},
            DataCategory.ALLERGIES: {"allergies.read", "view_allergies"},
            DataCategory.GENERAL_CONDITIONS: {
                "conditions.read",
                "general_conditions.read",
                "view_conditions",
            },
            DataCategory.OBSERVATIONS: {"observations.read", "view_observations"},
            DataCategory.ENCOUNTERS: {"encounters.read", "view_encounters"},
        }
        return {
            cat
            for cat in core_requested
            if bool(permitted_actions & action_map.get(cat, set()))
        }

    def list_caregiver_patients(self, *, actor: ActorContext) -> list[CaregiverPatientLinkDTO]:
        """Patients whose grant is active right now. Ended or revoked access drops out."""
        if actor.active_role != ActorRole.CAREGIVER:
            raise self._deny_role(
                actor,
                patient_id=None,
                action="caregiver.patients.list",
                resource_type="caregiver_patient_link",
                resource_id=None,
                message="Only an authenticated caregiver role can list delegated patients.",
            )
        now = utc_now()
        invitations = (
            self._db.execute(
                select(CaregiverInvitation)
                .where(
                    CaregiverInvitation.accepted_by_user_id == actor.user_id,
                    CaregiverInvitation.status == "accepted",
                )
                .order_by(CaregiverInvitation.accepted_at.desc())
            )
            .scalars()
            .all()
        )
        links: list[CaregiverPatientLinkDTO] = []
        for invitation in invitations:
            grant = next(
                (
                    g
                    for g in self._consent.list_patient_grants(
                        invitation.patient_id, active_only=True
                    )
                    if g.id == invitation.grant_id and g.grantee_user_id == actor.user_id
                ),
                None,
            )
            if grant is None or (
                grant.valid_until is not None and ensure_utc(grant.valid_until) <= now
            ):
                continue
            links.append(
                CaregiverPatientLinkDTO(
                    grant_id=grant.id,
                    patient_id=grant.patient_id,
                    patient_initials=self._patient_core.get_patient_initials(grant.patient_id),
                    relationship_label=invitation.relationship_label,
                    permitted_actions=grant.permitted_actions,
                    data_categories=grant.data_categories,
                    valid_until=grant.valid_until,
                )
            )
            self._record_audit(
                actor,
                patient_id=grant.patient_id,
                action="caregiver.patients.list",
                resource_type="caregiver_patient_link",
                resource_id=str(grant.id),
                purpose=AccessPurpose.CAREGIVER_SUPPORT,
            )
        return links

    def get_caregiver_patient_summary(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
        category: DataCategory | None = None,
    ) -> CaregiverPatientSummaryDTO:
        if actor.active_role != ActorRole.CAREGIVER:
            raise self._deny_role(
                actor,
                patient_id=patient_id,
                action="caregiver.summary.read",
                resource_type="caregiver_summary",
                resource_id=str(patient_id),
                message="Only an authenticated caregiver role can access delegated summaries.",
            )

        auth_action = self._resolve_caregiver_summary_action(patient_id, actor.user_id)
        required_categories = {category} if category is not None else set()
        decision = self._policy.authorize(
            actor,
            patient_id=patient_id,
            action=auth_action,
            categories=required_categories,
            resource_type="caregiver_summary",
            resource_id=str(patient_id),
            purpose=AccessPurpose.CAREGIVER_SUPPORT,
        )

        if not self._patient_core.patient_exists(patient_id):
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Patient record not found.",
            )

        effective_categories = (
            {category} if category is not None else set(decision.allowed_categories)
        )
        core_categories = self._filter_core_categories(
            effective_categories,
            decision.permitted_actions,
        )
        patient_summary = self._patient_core.get_patient_summary(patient_id, core_categories)
        patient_initials = self._patient_core.get_patient_initials(patient_id)

        upcoming_appointments: list[AppointmentDTO] = []
        if (
            self._coordination is not None
            and DataCategory.APPOINTMENTS in effective_categories
            and bool(decision.permitted_actions & _APPOINTMENT_READ_ACTIONS)
        ):
            upcoming_appointments = self._coordination.list_upcoming_appointments(
                patient_id,
                limit=20,
            )

        care_tasks: list[CareTaskDTO] = []
        if (
            self._coordination is not None
            and DataCategory.CARE_TASKS in effective_categories
            and bool(decision.permitted_actions & _CARE_TASK_READ_ACTIONS)
        ):
            care_tasks = self._coordination.list_patient_care_tasks(
                patient_id,
                limit=50,
            )

        return CaregiverPatientSummaryDTO(
            patient_id=patient_id,
            patient_initials=patient_initials,
            allowed_categories=sorted(decision.allowed_categories, key=lambda c: c.value),
            permitted_actions=sorted(decision.permitted_actions),
            patient_summary=patient_summary,
            upcoming_appointments=upcoming_appointments,
            care_tasks=care_tasks,
        )

    def mark_invitation_revoked_for_grant(self, grant_id: UUID) -> int:
        rows = (
            self._db.execute(
                select(CaregiverInvitation).where(
                    CaregiverInvitation.grant_id == grant_id,
                    CaregiverInvitation.status != "revoked",
                )
            )
            .scalars()
            .all()
        )
        if not rows:
            return 0
        now = utc_now()
        for row in rows:
            row.status = "revoked"
            row.revoked_at = now
        self._db.commit()
        return len(rows)
