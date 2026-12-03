"""Five-gate RBAC & Consent PolicyEngine (`docs/security/authorization-rbac.md`)."""

from collections.abc import Callable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.security.models import PatientAccessGrant
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    AuditOutcome,
    DataCategory,
    GrantStatus,
    GrantType,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext, PermissionDecision
from app.shared.time import ensure_utc, utc_now

ALL_DATA_CATEGORIES: set[DataCategory] = set(DataCategory)
CLINICIAN_DEFAULT_CATEGORIES: set[DataCategory] = {
    DataCategory.PROFILE,
    DataCategory.ALLERGIES,
    DataCategory.GENERAL_CONDITIONS,
    DataCategory.OBSERVATIONS,
    DataCategory.DOCUMENTS,
    DataCategory.MEDICATIONS,
    DataCategory.PRESCRIPTIONS,
    DataCategory.ENCOUNTERS,
    DataCategory.CARE_TASKS,
    DataCategory.APPOINTMENTS,
}
CLINIC_STAFF_CATEGORIES: set[DataCategory] = {
    DataCategory.PROFILE,
    DataCategory.APPOINTMENTS,
}

PatientOwnerResolver = Callable[[UUID], UUID | None]


def _default_patient_owner_resolver(patient_id: UUID) -> UUID | None:
    """Phase 2 fallback until Member 2 wires `patient_core` lookup."""
    return patient_id


class PolicyEngine:
    """Evaluates authentication context, org membership, relationships, scope, and consent."""

    def __init__(
        self,
        db: Session,
        *,
        org_service: OrganizationServiceProtocol,
        audit_service: AuditServiceProtocol,
        patient_owner_resolver: PatientOwnerResolver | None = None,
    ) -> None:
        self._db = db
        self._org_service = org_service
        self._audit_service = audit_service
        self._resolve_patient_owner = patient_owner_resolver or _default_patient_owner_resolver

    def _audit(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        resource_type: str,
        resource_id: str | None,
        purpose: AccessPurpose,
        outcome: AuditOutcome,
        reason: str | None = None,
    ) -> None:
        self._audit_service.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=purpose,
                outcome=outcome,
                request_id=actor.request_id,
                metadata_json={"reason": reason} if reason else None,
            )
        )

    def _deny(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        resource_type: str,
        resource_id: str | None,
        purpose: AccessPurpose,
        code: ErrorCode,
        message: str,
        write_audit: bool = True,
    ) -> WaselCareError:
        if write_audit:
            self._audit(
                actor,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=purpose,
                outcome=AuditOutcome.DENIED,
                reason=code.value,
            )
        return WaselCareError(
            status_code=403,
            code=code,
            message=message,
            details={"active_role": actor.active_role.value},
        )

    def _matching_grants(
        self,
        *,
        patient_id: UUID,
        user_id: UUID,
        org_id: UUID | None,
        grant_types: set[GrantType],
    ) -> tuple[list[PatientAccessGrant], bool]:
        """Return active unexpired grants plus flag indicating if revoked/expired grants exist."""
        now = utc_now()
        stmt = select(PatientAccessGrant).where(
            PatientAccessGrant.patient_id == patient_id,
            PatientAccessGrant.grant_type.in_([gt.value for gt in grant_types]),
        )
        rows = self._db.execute(stmt).scalars().all()
        active_grants: list[PatientAccessGrant] = []
        had_inactive_or_expired = False

        for grant in rows:
            applies_to_user = grant.grantee_user_id == user_id
            applies_to_org = org_id is not None and grant.grantee_org_id == org_id
            if not (applies_to_user or applies_to_org):
                continue

            valid_from = ensure_utc(grant.valid_from)
            valid_until = ensure_utc(grant.valid_until) if grant.valid_until else None
            if (
                grant.status == GrantStatus.ACTIVE.value
                and valid_from <= now
                and (valid_until is None or valid_until > now)
            ):
                active_grants.append(grant)
            else:
                had_inactive_or_expired = True

        return active_grants, had_inactive_or_expired

    def _evaluate(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        categories: set[DataCategory],
        resource_type: str,
        resource_id: str | None,
        purpose: AccessPurpose,
        write_audit: bool,
    ) -> PermissionDecision:
        role = actor.active_role

        if role == ActorRole.PATIENT:
            owner_user_id = self._resolve_patient_owner(patient_id)
            if owner_user_id != actor.user_id:
                raise self._deny(
                    actor,
                    patient_id=patient_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    purpose=purpose,
                    code=ErrorCode.ACCESS_DENIED_RELATIONSHIP,
                    message="Patients can only access their own medical record.",
                    write_audit=write_audit,
                )
            return PermissionDecision(
                allowed=True,
                allowed_categories=set(ALL_DATA_CATEGORIES),
                permitted_actions={"*"},
            )

        if role == ActorRole.PHARMACIST:
            raise self._deny(
                actor,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=purpose,
                code=ErrorCode.ACCESS_DENIED_SCOPE,
                message=(
                    "Pharmacists have prescription verification access only "
                    "and cannot access general patient records."
                ),
                write_audit=write_audit,
            )

        if role == ActorRole.ADMIN:
            if resource_type == "audit_history" and purpose == AccessPurpose.AUDIT_REVIEW:
                return PermissionDecision(
                    allowed=True,
                    allowed_categories=set(),
                    permitted_actions={"audit.read"},
                )
            raise self._deny(
                actor,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=purpose,
                code=ErrorCode.ACCESS_DENIED_SCOPE,
                message="Administrators cannot browse clinical patient categories without consent.",
                write_audit=write_audit,
            )

        if role == ActorRole.CLINIC_STAFF:
            # Staff are never on a care team themselves: their relationship is the clinic's own.
            treated_here = self._org_service.has_active_care_team_in_organization(
                patient_id,
                actor.organization_id,
            )
            org_grants, had_expired = self._matching_grants(
                patient_id=patient_id,
                user_id=actor.user_id,
                org_id=actor.organization_id,
                grant_types={GrantType.ORGANIZATION_SHARE},
            )
            if not treated_here and not org_grants:
                code = (
                    ErrorCode.CONSENT_REVOKED_OR_EXPIRED
                    if had_expired
                    else ErrorCode.ACCESS_DENIED_RELATIONSHIP
                )
                raise self._deny(
                    actor,
                    patient_id=patient_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    purpose=purpose,
                    code=code,
                    message="No active clinic relationship exists for this patient.",
                    write_audit=write_audit,
                )
            if not categories.issubset(CLINIC_STAFF_CATEGORIES):
                raise self._deny(
                    actor,
                    patient_id=patient_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    purpose=purpose,
                    code=ErrorCode.ACCESS_DENIED_SCOPE,
                    message="Clinic staff cannot access clinical notes or condition records.",
                    write_audit=write_audit,
                )
            return PermissionDecision(
                allowed=True,
                allowed_categories=set(CLINIC_STAFF_CATEGORIES),
                permitted_actions={"profile.read", "profile.create", "appointments.manage"},
            )

        if role == ActorRole.CLINICIAN:
            allowed_cats: set[DataCategory] = set()
            care_team = self._org_service.get_active_care_team_membership(
                patient_id,
                actor.user_id,
                actor.organization_id,
            )
            if care_team is not None:
                allowed_cats.update(care_team.allowed_categories)

            grants, had_expired = self._matching_grants(
                patient_id=patient_id,
                user_id=actor.user_id,
                org_id=actor.organization_id,
                grant_types={GrantType.CLINICIAN_SHARE, GrantType.ORGANIZATION_SHARE},
            )
            for grant in grants:
                allowed_cats.update(DataCategory(c) for c in grant.data_categories)

            if not allowed_cats:
                code = (
                    ErrorCode.CONSENT_REVOKED_OR_EXPIRED
                    if had_expired
                    else ErrorCode.ACCESS_DENIED_RELATIONSHIP
                )
                raise self._deny(
                    actor,
                    patient_id=patient_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    purpose=purpose,
                    code=code,
                    message="Clinician does not have an active care relationship or share grant.",
                    write_audit=write_audit,
                )

            if not categories.issubset(allowed_cats):
                raise self._deny(
                    actor,
                    patient_id=patient_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    purpose=purpose,
                    code=ErrorCode.ACCESS_DENIED_SCOPE,
                    message="Requested data category is outside clinician care scope.",
                    write_audit=write_audit,
                )
            return PermissionDecision(
                allowed=True,
                allowed_categories=allowed_cats,
                permitted_actions={"*"},
            )

        if role == ActorRole.CAREGIVER:
            grants, had_expired = self._matching_grants(
                patient_id=patient_id,
                user_id=actor.user_id,
                org_id=None,
                grant_types={GrantType.CAREGIVER_DELEGATION},
            )
            if not grants:
                code = (
                    ErrorCode.CONSENT_REVOKED_OR_EXPIRED
                    if had_expired
                    else ErrorCode.ACCESS_DENIED_RELATIONSHIP
                )
                raise self._deny(
                    actor,
                    patient_id=patient_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    purpose=purpose,
                    code=code,
                    message="No active caregiver grant exists for this patient.",
                    write_audit=write_audit,
                )
            allowed_cats = set()
            allowed_actions = set()
            for grant in grants:
                allowed_cats.update(DataCategory(c) for c in grant.data_categories)
                allowed_actions.update(grant.permitted_actions)

            if not categories.issubset(allowed_cats) or (
                action and action not in allowed_actions
            ):
                raise self._deny(
                    actor,
                    patient_id=patient_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    purpose=purpose,
                    code=ErrorCode.ACCESS_DENIED_SCOPE,
                    message=(
                        "Requested action or data category is not permitted by caregiver grant."
                    ),
                    write_audit=write_audit,
                )
            return PermissionDecision(
                allowed=True,
                allowed_categories=allowed_cats,
                permitted_actions=allowed_actions,
            )

        raise self._deny(
            actor,
            patient_id=patient_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            purpose=purpose,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message="Unsupported role for patient-scoped access.",
            write_audit=write_audit,
        )

    def authorize(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        categories: set[DataCategory],
        resource_type: str,
        resource_id: str | None = None,
        purpose: AccessPurpose | None = None,
        write_audit: bool = True,
    ) -> PermissionDecision:
        effective_purpose = purpose or actor.purpose
        decision = self._evaluate(
            actor,
            patient_id=patient_id,
            action=action,
            categories=categories,
            resource_type=resource_type,
            resource_id=resource_id,
            purpose=effective_purpose,
            write_audit=write_audit,
        )
        if write_audit:
            self._audit(
                actor,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=effective_purpose,
                outcome=AuditOutcome.ALLOWED,
            )
        return decision

    def get_allowed_categories(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
    ) -> set[DataCategory]:
        """Resolve allowed DataCategory set safely without throwing on empty scope."""
        try:
            decision = self._evaluate(
                actor,
                patient_id=patient_id,
                action="ai.scope_resolve",
                categories=set(),
                resource_type="ai_scope",
                resource_id=None,
                purpose=actor.purpose,
                write_audit=False,
            )
            return decision.allowed_categories
        except WaselCareError:
            return set()
