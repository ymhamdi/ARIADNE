"""Service implementation for shared `condition_registry` (`condition_registry` schema)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.condition_registry.models import ConditionCase
from app.modules.condition_registry.schemas import ConditionCaseCreate, ConditionCaseDTO
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.security.interfaces import PolicyEngineProtocol
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    AuditOutcome,
    ConditionCaseStatus,
    ConditionModuleType,
    DataCategory,
    VerificationStatus,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext
from app.shared.time import utc_now

_MODULE_TO_CATEGORY: dict[ConditionModuleType, DataCategory] = {
    ConditionModuleType.CANCER: DataCategory.CANCER,
    ConditionModuleType.DIABETES: DataCategory.DIABETES,
}
_OPEN_STATUSES = (ConditionCaseStatus.ACTIVE.value, ConditionCaseStatus.REMISSION.value)


class ConditionRegistryService:
    """Manages shared `ConditionCase` lifecycle and cross-module visibility."""

    def __init__(
        self,
        db: Session,
        *,
        policy: PolicyEngineProtocol,
        audit: AuditServiceProtocol,
        event_bus: EventBusProtocol,
        patient_core: PatientCoreServiceProtocol,
    ) -> None:
        self._db = db
        self._policy = policy
        self._audit = audit
        self._event_bus = event_bus
        self._patient_core = patient_core

    def _to_dto(self, row: ConditionCase) -> ConditionCaseDTO:
        return ConditionCaseDTO(
            id=row.id,
            patient_id=row.patient_id,
            module_type=ConditionModuleType(row.module_type),
            status=ConditionCaseStatus(row.status),
            lead_clinician_id=row.lead_clinician_id,
            lead_org_id=row.lead_org_id,
            opened_at=row.opened_at,
            closed_at=row.closed_at,
        )

    def _audit_denied(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        reason: ErrorCode,
    ) -> None:
        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action=action,
                resource_type="condition_case",
                purpose=actor.purpose or AccessPurpose.TREATMENT,
                outcome=AuditOutcome.DENIED,
                request_id=actor.request_id,
                metadata_json={"reason": reason.value},
            )
        )

    def list_patient_cases(
        self,
        patient_id: UUID,
        *,
        statuses: set[ConditionCaseStatus] | None = None,
    ) -> list[ConditionCaseDTO]:
        stmt = (
            select(ConditionCase)
            .where(ConditionCase.patient_id == patient_id)
            .order_by(ConditionCase.opened_at.asc())
        )
        if statuses:
            stmt = stmt.where(ConditionCase.status.in_([s.value for s in statuses]))
        rows = self._db.execute(stmt).scalars().all()
        return [self._to_dto(row) for row in rows]

    def get_case(self, case_id: UUID) -> ConditionCaseDTO | None:
        row = self._db.execute(
            select(ConditionCase).where(ConditionCase.id == case_id)
        ).scalar_one_or_none()
        return self._to_dto(row) if row is not None else None

    def list_cases_for_actor(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
        statuses: set[ConditionCaseStatus] | None = None,
    ) -> list[ConditionCaseDTO]:
        if actor.active_role == ActorRole.PHARMACIST:
            self._audit_denied(
                actor,
                patient_id=patient_id,
                action="condition_case.list",
                reason=ErrorCode.ACCESS_DENIED_ROLE,
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Pharmacists do not have access to clinical condition cases.",
            )

        decision = self._policy.authorize(
            actor,
            patient_id=patient_id,
            action="condition_case.list",
            categories=set(),
            resource_type="condition_case",
            resource_id=str(patient_id),
        )
        if not self._patient_core.patient_exists(patient_id):
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Patient not found.",
            )

        cases = self.list_patient_cases(patient_id, statuses=statuses)
        return [
            case
            for case in cases
            if _MODULE_TO_CATEGORY[case.module_type] in decision.allowed_categories
        ]

    def activate_case(
        self,
        patient_id: UUID,
        payload: ConditionCaseCreate,
        *,
        actor: ActorContext,
    ) -> ConditionCaseDTO:
        if actor.active_role not in {ActorRole.CLINICIAN, ActorRole.ADMIN}:
            self._audit_denied(
                actor,
                patient_id=patient_id,
                action="condition_case.activate",
                reason=ErrorCode.ACCESS_DENIED_ROLE,
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Only clinicians or administrators may activate condition cases.",
            )

        required_category = _MODULE_TO_CATEGORY[payload.module_type]
        self._policy.authorize(
            actor,
            patient_id=patient_id,
            action="condition_case.activate",
            categories={required_category},
            resource_type="condition_case",
            resource_id=str(patient_id),
        )
        if not self._patient_core.patient_exists(patient_id):
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Patient not found.",
            )

        existing = self._db.execute(
            select(ConditionCase.id).where(
                ConditionCase.patient_id == patient_id,
                ConditionCase.module_type == payload.module_type.value,
                ConditionCase.status.in_(_OPEN_STATUSES),
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise WaselCareError(
                status_code=409,
                code=ErrorCode.DUPLICATE_RESOURCE,
                message=(
                    f"An open {payload.module_type.value} case already exists for this patient."
                ),
            )

        lead_clinician_id = payload.lead_clinician_id or (
            actor.user_id if actor.active_role == ActorRole.CLINICIAN else None
        )
        return self._open_case(
            patient_id,
            payload.module_type,
            actor=actor,
            lead_clinician_id=lead_clinician_id,
            lead_org_id=payload.lead_org_id or actor.organization_id,
            verification_status=VerificationStatus.CLINICIAN_VERIFIED,
        )

    def activate_case_from_patient_confirmation(
        self,
        patient_id: UUID,
        module_type: ConditionModuleType,
        *,
        patient_user_id: UUID,
        request_id: str,
    ) -> ConditionCaseDTO | None:
        """Open a case because the patient confirmed a diagnosis stated in their own document.

        Only the patient who owns the record may trigger this. The case carries
        `patient_confirmed` provenance and no lead clinician; clinician-owned settings
        (targets, treatment plans) stay pending until a clinician sets them. Returns `None`
        when an open case already exists or the reviewer is not the record owner.
        """
        actor = ActorContext(
            user_id=patient_user_id,
            active_role=ActorRole.PATIENT,
            organization_id=None,
            purpose=AccessPurpose.SELF_MANAGEMENT,
            request_id=request_id,
        )
        owner = self._patient_core.get_patient_owner_user_id(patient_id)
        if owner is None or owner != patient_user_id:
            self._audit_denied(
                actor,
                patient_id=patient_id,
                action="condition_case.activate_from_patient_confirmation",
                reason=ErrorCode.ACCESS_DENIED_RELATIONSHIP,
            )
            return None
        existing = self._db.execute(
            select(ConditionCase.id).where(
                ConditionCase.patient_id == patient_id,
                ConditionCase.module_type == module_type.value,
                ConditionCase.status.in_(_OPEN_STATUSES),
            )
        ).scalar_one_or_none()
        if existing is not None:
            return None
        return self._open_case(
            patient_id,
            module_type,
            actor=actor,
            lead_clinician_id=None,
            lead_org_id=None,
            verification_status=VerificationStatus.PATIENT_CONFIRMED,
        )

    def _open_case(
        self,
        patient_id: UUID,
        module_type: ConditionModuleType,
        *,
        actor: ActorContext,
        lead_clinician_id: UUID | None,
        lead_org_id: UUID | None,
        verification_status: VerificationStatus,
    ) -> ConditionCaseDTO:
        row = ConditionCase(
            patient_id=patient_id,
            module_type=module_type.value,
            status=ConditionCaseStatus.ACTIVE.value,
            lead_clinician_id=lead_clinician_id,
            lead_org_id=lead_org_id,
            opened_at=utc_now(),
            created_by_user_id=actor.user_id,
        )
        self._db.add(row)
        self._db.commit()
        self._db.refresh(row)

        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action="condition_case.activated",
                resource_type="condition_case",
                resource_id=str(row.id),
                purpose=actor.purpose or AccessPurpose.TREATMENT,
                outcome=AuditOutcome.ALLOWED,
                request_id=actor.request_id,
                metadata_json={"verification_status": verification_status.value},
            )
        )
        self._event_bus.publish(
            DomainEvent(
                event_name="ConditionCaseActivated",
                producer_module="condition_registry",
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=patient_id,
                correlation_id=actor.request_id,
                payload={
                    "condition_case_id": str(row.id),
                    "module_type": row.module_type,
                    "lead_clinician_id": (
                        str(row.lead_clinician_id) if row.lead_clinician_id else None
                    ),
                    "verification_status": verification_status.value,
                },
            )
        )
        return self._to_dto(row)

    def update_case_status(
        self,
        case_id: UUID,
        status: ConditionCaseStatus,
        *,
        actor: ActorContext,
    ) -> ConditionCaseDTO:
        row = self._db.execute(
            select(ConditionCase).where(ConditionCase.id == case_id)
        ).scalar_one_or_none()
        if row is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Condition case not found.",
            )

        if actor.active_role not in {ActorRole.CLINICIAN, ActorRole.ADMIN}:
            self._audit_denied(
                actor,
                patient_id=row.patient_id,
                action="condition_case.update_status",
                reason=ErrorCode.ACCESS_DENIED_ROLE,
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Only clinicians or administrators may update condition case status.",
            )

        module_type = ConditionModuleType(row.module_type)
        required_category = _MODULE_TO_CATEGORY[module_type]
        self._policy.authorize(
            actor,
            patient_id=row.patient_id,
            action="condition_case.update_status",
            categories={required_category},
            resource_type="condition_case",
            resource_id=str(row.id),
        )

        row.status = status.value
        row.closed_at = utc_now() if status == ConditionCaseStatus.CLOSED else None
        self._db.commit()
        self._db.refresh(row)

        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=row.patient_id,
                action="condition_case.status_updated",
                resource_type="condition_case",
                resource_id=str(row.id),
                purpose=actor.purpose or AccessPurpose.TREATMENT,
                outcome=AuditOutcome.ALLOWED,
                request_id=actor.request_id,
                metadata_json={"status": row.status},
            )
        )
        return self._to_dto(row)
