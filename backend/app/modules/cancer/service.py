"""Cancer module application service (Member 5).

Request pipeline for every actor-facing method:

1. Resolve the registry `ConditionCase` (404 unless it exists and `module_type == "cancer"`).
2. Module authorship rule (clinician-only writes, symptom reporters) -> 403 `ACCESS_DENIED_ROLE`
   with a `denied` AuditEvent. This runs BEFORE the PolicyEngine so a role-forbidden write is
   never logged as `allowed`.
3. `PolicyEngine.authorize(..., categories={DataCategory.CANCER})` -> relationship, scope,
   consent gates + `allowed`/`denied` AuditEvent (Member 1).
4. Domain logic, commit, then `ConditionMeasurementRecorded` (identifiers only, no PHI).

Clinical safety: this service stores and returns clinician-entered data. It never selects
regimens, computes doses, schedules cycles, triages symptoms, or advances statuses on its own.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.cancer.enums import (
    SESSION_UPCOMING_STATUSES,
    CancerRecordType,
    ChemoCycleStatus,
    TreatmentPlanStatus,
    TreatmentSessionStatus,
    assert_cycle_transition,
    assert_session_transition,
)
from app.modules.cancer.models import (
    CancerCase,
    CancerSymptomReport,
    ChemoCycle,
    OncologyFollowUp,
    TreatmentPlan,
    TreatmentSession,
)
from app.modules.cancer.ports import ConditionCaseRef, ConditionRegistryPort, PatientCorePort
from app.modules.cancer.schemas import (
    CancerProfileDTO,
    CancerProfileUpdate,
    CancerSummaryDTO,
    CancerSymptomReportCreate,
    CancerSymptomReportDTO,
    ChemoCycleDTO,
    ChemoCycleStatusUpdate,
    OncologyFollowUpCreate,
    OncologyFollowUpDTO,
    TreatmentPlanCreate,
    TreatmentPlanDTO,
    TreatmentPlanSummaryDTO,
    TreatmentSessionCreate,
    TreatmentSessionDTO,
    TreatmentSessionStatusUpdate,
)
from app.security.interfaces import PolicyEngineProtocol
from app.shared.enums import (
    ActorRole,
    AuditOutcome,
    ConditionCaseStatus,
    ConditionModuleType,
    DataCategory,
    VerificationStatus,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext, BaseDTO, PaginatedResponse
from app.shared.time import ensure_utc, utc_now

EVENT_CONDITION_MEASUREMENT_RECORDED = "ConditionMeasurementRecorded"
PRODUCER_MODULE = "cancer"


class CancerAction:
    """Action strings passed to `PolicyEngine.authorize` and written to AuditEvents.

    `VIEW` and `RECORD_SYMPTOM` are the only actions a caregiver can ever hold for this module:
    a caregiver grant must list them in `permitted_actions` AND include `cancer` in
    `data_categories`. All other actions are clinician-only.
    """

    VIEW = "view_cancer"
    RECORD_SYMPTOM = "record_symptom"
    PROFILE_UPDATE = "cancer.profile.update"
    PLAN_CREATE = "cancer.treatment_plan.create"
    CYCLE_UPDATE = "cancer.chemo_cycle.update_status"
    SESSION_CREATE = "cancer.treatment_session.create"
    SESSION_UPDATE = "cancer.treatment_session.update_status"
    FOLLOW_UP_CREATE = "cancer.follow_up.create"


class CancerResource:
    PROFILE = "cancer_profile"
    TREATMENT_PLAN = "treatment_plan"
    CHEMO_CYCLE = "chemo_cycle"
    TREATMENT_SESSION = "treatment_session"
    SYMPTOM_REPORT = "cancer_symptom_report"
    FOLLOW_UP = "oncology_follow_up"


CLINICIAN_ONLY: frozenset[ActorRole] = frozenset({ActorRole.CLINICIAN})
SYMPTOM_REPORTERS: frozenset[ActorRole] = frozenset(
    {ActorRole.PATIENT, ActorRole.CLINICIAN, ActorRole.CAREGIVER}
)
RECENT_SYMPTOMS_IN_SUMMARY = 5

DTO = TypeVar("DTO", bound=BaseDTO)


def _not_found(message: str) -> WaselCareError:
    return WaselCareError(status_code=404, code=ErrorCode.RESOURCE_NOT_FOUND, message=message)


class CancerService:
    """Implements `CancerServiceProtocol` plus the actor-facing REST use cases."""

    def __init__(
        self,
        db: Session,
        *,
        registry: ConditionRegistryPort,
        patient_core: PatientCorePort,
        policy: PolicyEngineProtocol,
        audit: AuditServiceProtocol,
        event_bus: EventBusProtocol,
    ) -> None:
        self._db = db
        self._registry = registry
        self._patient_core = patient_core
        self._policy = policy
        self._audit = audit
        self._event_bus = event_bus

    # ----------------------------------------------------------------------------------------
    # Access helpers
    # ----------------------------------------------------------------------------------------

    def _load_case(self, condition_case_id: UUID) -> ConditionCaseRef:
        case = self._registry.get_condition_case(condition_case_id)
        if case is None or case.module_type != ConditionModuleType.CANCER:
            raise _not_found("Cancer condition case not found.")
        return case

    def _authorize(
        self,
        actor: ActorContext,
        case: ConditionCaseRef,
        *,
        action: str,
        resource_type: str,
        resource_id: UUID | None = None,
        allowed_roles: frozenset[ActorRole] | None = None,
    ) -> None:
        rid = str(resource_id) if resource_id is not None else None
        if allowed_roles is not None and actor.active_role not in allowed_roles:
            self._audit.record_event(
                AuditEventCreate(
                    actor_user_id=actor.user_id,
                    actor_role=actor.active_role,
                    organization_id=actor.organization_id,
                    patient_id=case.patient_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=rid,
                    purpose=actor.purpose,
                    outcome=AuditOutcome.DENIED,
                    request_id=actor.request_id,
                    metadata_json={"reason": ErrorCode.ACCESS_DENIED_ROLE.value},
                )
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Your active role cannot perform this oncology action.",
                details={
                    "active_role": actor.active_role.value,
                    "allowed_roles": sorted(role.value for role in allowed_roles),
                    "required_category": DataCategory.CANCER.value,
                },
            )
        self._policy.authorize(
            actor,
            patient_id=case.patient_id,
            action=action,
            categories={DataCategory.CANCER},
            resource_type=resource_type,
            resource_id=rid,
        )

    @staticmethod
    def _assert_case_open(case: ConditionCaseRef) -> None:
        if case.status == ConditionCaseStatus.CLOSED:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message="This cancer case is closed; new oncology records cannot be added.",
                details={"case_status": case.status.value},
            )

    def _paginate(
        self,
        stmt: Select[Any],
        count_stmt: Select[Any],
        dto: type[DTO],
        *,
        limit: int,
        offset: int,
    ) -> PaginatedResponse[DTO]:
        total = int(self._db.execute(count_stmt).scalar_one())
        rows: Sequence[object] = self._db.execute(stmt.limit(limit).offset(offset)).scalars().all()
        return PaginatedResponse[dto](  # type: ignore[valid-type]  # runtime-parametrized DTO
            items=[dto.model_validate(row) for row in rows],
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(rows) < total,
        )

    def _publish_measurement(
        self,
        actor: ActorContext,
        case: ConditionCaseRef,
        *,
        record_type: CancerRecordType,
        record_id: UUID,
        effective_at: datetime,
        verification_status: VerificationStatus,
    ) -> None:
        """Emit `ConditionMeasurementRecorded` carrying identifiers only (event-contracts.md)."""
        self._event_bus.publish(
            DomainEvent(
                event_name=EVENT_CONDITION_MEASUREMENT_RECORDED,
                producer_module=PRODUCER_MODULE,
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=case.patient_id,
                correlation_id=actor.request_id,
                payload={
                    "condition_case_id": str(case.id),
                    "module_type": ConditionModuleType.CANCER.value,
                    "data_category": DataCategory.CANCER.value,
                    "record_type": record_type.value,
                    "record_id": str(record_id),
                    "effective_at": ensure_utc(effective_at).isoformat(),
                    "verification_status": verification_status.value,
                },
            )
        )

    # ----------------------------------------------------------------------------------------
    # Oncology profile
    # ----------------------------------------------------------------------------------------

    def get_profile(self, condition_case_id: UUID, *, actor: ActorContext) -> CancerProfileDTO:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.VIEW, resource_type=CancerResource.PROFILE,
            resource_id=case.id,
        )
        profile = self._db.get(CancerCase, case.id)
        if profile is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Oncology profile has not been recorded by a clinician yet.",
                details={"reason": "profile_not_recorded"},
            )
        return CancerProfileDTO.model_validate(profile)

    def upsert_profile(
        self,
        condition_case_id: UUID,
        payload: CancerProfileUpdate,
        *,
        actor: ActorContext,
    ) -> CancerProfileDTO:
        """Create (first PATCH) or partially update the clinician-authored profile."""
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.PROFILE_UPDATE,
            resource_type=CancerResource.PROFILE, resource_id=case.id,
            allowed_roles=CLINICIAN_ONLY,
        )
        self._assert_case_open(case)

        updates = payload.model_dump(exclude_unset=True)
        profile = self._db.get(CancerCase, case.id)
        if profile is None:
            if not payload.diagnosis_label:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="diagnosis_label is required when recording a new oncology profile.",
                )
            if not self._patient_core.patient_exists(case.patient_id):
                raise _not_found("Patient not found.")
            self._assert_no_other_active_profile(case)
            profile = CancerCase(condition_case_id=case.id, patient_id=case.patient_id)
            self._db.add(profile)
        elif "diagnosis_label" in updates and not updates["diagnosis_label"]:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="diagnosis_label cannot be cleared.",
            )

        for field, value in updates.items():
            setattr(profile, field, value)
        profile.verification_status = VerificationStatus.CLINICIAN_VERIFIED.value
        profile.recorded_by_user_id = actor.user_id
        profile.recorded_by_role = actor.active_role.value
        self._db.commit()
        self._db.refresh(profile)
        return CancerProfileDTO.model_validate(profile)

    def _assert_no_other_active_profile(self, case: ConditionCaseRef) -> None:
        """A patient may hold only one *active* cancer case profile at a time."""
        other_ids = self._db.execute(
            select(CancerCase.condition_case_id).where(
                CancerCase.patient_id == case.patient_id,
                CancerCase.condition_case_id != case.id,
            )
        ).scalars().all()
        for other_id in other_ids:
            other = self._registry.get_condition_case(other_id)
            if other is not None and other.status == ConditionCaseStatus.ACTIVE:
                raise WaselCareError(
                    status_code=409,
                    code=ErrorCode.DUPLICATE_RESOURCE,
                    message="This patient already has an active cancer case profile.",
                    details={"existing_condition_case_id": str(other_id)},
                )

    # ----------------------------------------------------------------------------------------
    # Treatment plans & chemo cycles
    # ----------------------------------------------------------------------------------------

    def list_treatment_plans(
        self,
        condition_case_id: UUID,
        *,
        actor: ActorContext,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[TreatmentPlanDTO]:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.VIEW, resource_type=CancerResource.TREATMENT_PLAN
        )
        where = TreatmentPlan.condition_case_id == case.id
        stmt = (
            select(TreatmentPlan)
            .where(where)
            .options(selectinload(TreatmentPlan.cycles))
            .order_by(TreatmentPlan.created_at.desc())
        )
        count = select(func.count()).select_from(TreatmentPlan).where(where)
        return self._paginate(stmt, count, TreatmentPlanDTO, limit=limit, offset=offset)

    def create_treatment_plan(
        self,
        condition_case_id: UUID,
        payload: TreatmentPlanCreate,
        *,
        actor: ActorContext,
    ) -> TreatmentPlanDTO:
        """Persist a clinician-authored plan. Cycles are taken verbatim from the request."""
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.PLAN_CREATE,
            resource_type=CancerResource.TREATMENT_PLAN, allowed_roles=CLINICIAN_ONLY,
        )
        self._assert_case_open(case)

        plan = TreatmentPlan(
            condition_case_id=case.id,
            patient_id=case.patient_id,
            regimen_name=payload.regimen_name,
            protocol_ref=payload.protocol_ref,
            planned_cycles=payload.planned_cycles,
            start_date=payload.start_date,
            status=payload.status.value,
            approved_by_clinician_id=actor.user_id,
            organization_id=actor.organization_id,
        )
        plan.cycles = [
            ChemoCycle(
                cycle_number=cycle.cycle_number,
                planned_start_date=cycle.planned_start_date,
                status=ChemoCycleStatus.PLANNED.value,
            )
            for cycle in sorted(payload.cycles, key=lambda c: c.cycle_number)
        ]
        self._db.add(plan)
        self._db.commit()
        self._db.refresh(plan)
        return TreatmentPlanDTO.model_validate(plan)

    def _get_cycle(self, case: ConditionCaseRef, cycle_id: UUID) -> ChemoCycle:
        cycle = self._db.execute(
            select(ChemoCycle)
            .join(TreatmentPlan, ChemoCycle.treatment_plan_id == TreatmentPlan.id)
            .where(ChemoCycle.id == cycle_id, TreatmentPlan.condition_case_id == case.id)
        ).scalar_one_or_none()
        if cycle is None:
            raise _not_found("Chemo cycle not found for this cancer case.")
        return cycle

    def update_cycle_status(
        self,
        condition_case_id: UUID,
        cycle_id: UUID,
        payload: ChemoCycleStatusUpdate,
        *,
        actor: ActorContext,
    ) -> ChemoCycleDTO:
        """Apply an explicit clinician status change (service-level; no REST route yet)."""
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.CYCLE_UPDATE,
            resource_type=CancerResource.CHEMO_CYCLE, resource_id=cycle_id,
            allowed_roles=CLINICIAN_ONLY,
        )
        cycle = self._get_cycle(case, cycle_id)
        assert_cycle_transition(ChemoCycleStatus(cycle.status), payload.status)
        cycle.status = payload.status.value
        self._db.commit()
        self._db.refresh(cycle)
        return ChemoCycleDTO.model_validate(cycle)

    # ----------------------------------------------------------------------------------------
    # Treatment sessions
    # ----------------------------------------------------------------------------------------

    def list_treatment_sessions(
        self,
        condition_case_id: UUID,
        *,
        actor: ActorContext,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[TreatmentSessionDTO]:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.VIEW,
            resource_type=CancerResource.TREATMENT_SESSION,
        )
        where = TreatmentSession.condition_case_id == case.id
        stmt = select(TreatmentSession).where(where).order_by(TreatmentSession.scheduled_at.asc())
        count = select(func.count()).select_from(TreatmentSession).where(where)
        return self._paginate(stmt, count, TreatmentSessionDTO, limit=limit, offset=offset)

    def create_treatment_session(
        self,
        condition_case_id: UUID,
        payload: TreatmentSessionCreate,
        *,
        actor: ActorContext,
    ) -> TreatmentSessionDTO:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.SESSION_CREATE,
            resource_type=CancerResource.TREATMENT_SESSION, allowed_roles=CLINICIAN_ONLY,
        )
        self._assert_case_open(case)
        cycle = self._get_cycle(case, payload.cycle_id)

        session = TreatmentSession(
            cycle_id=cycle.id,
            condition_case_id=case.id,
            patient_id=case.patient_id,
            facility_org_id=payload.facility_org_id or actor.organization_id,
            scheduled_at=payload.scheduled_at,
            actual_at=payload.actual_at,
            status=payload.status.value,
            clinician_note_ref=payload.clinician_note_ref,
            recorded_by_user_id=actor.user_id,
        )
        self._db.add(session)
        self._db.commit()
        self._db.refresh(session)
        self._publish_measurement(
            actor, case,
            record_type=CancerRecordType.TREATMENT_SESSION,
            record_id=session.id,
            effective_at=payload.actual_at or payload.scheduled_at,
            verification_status=VerificationStatus.CLINICIAN_VERIFIED,
        )
        return TreatmentSessionDTO.model_validate(session)

    def update_session_status(
        self,
        condition_case_id: UUID,
        session_id: UUID,
        payload: TreatmentSessionStatusUpdate,
        *,
        actor: ActorContext,
    ) -> TreatmentSessionDTO:
        """Apply an explicit clinician status change (service-level; no REST route yet)."""
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.SESSION_UPDATE,
            resource_type=CancerResource.TREATMENT_SESSION, resource_id=session_id,
            allowed_roles=CLINICIAN_ONLY,
        )
        session = self._db.execute(
            select(TreatmentSession).where(
                TreatmentSession.id == session_id,
                TreatmentSession.condition_case_id == case.id,
            )
        ).scalar_one_or_none()
        if session is None:
            raise _not_found("Treatment session not found for this cancer case.")

        target = payload.status
        assert_session_transition(TreatmentSessionStatus(session.status), target)
        if target == TreatmentSessionStatus.COMPLETED:
            if payload.actual_at is None:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="actual_at is required to mark a session completed.",
                )
            session.actual_at = payload.actual_at
        elif payload.actual_at is not None:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="actual_at can only be set when marking a session completed.",
            )
        if payload.scheduled_at is not None:
            if target not in SESSION_UPCOMING_STATUSES:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="scheduled_at can only change when (re)scheduling or postponing.",
                )
            session.scheduled_at = payload.scheduled_at
        session.status = target.value
        self._db.commit()
        self._db.refresh(session)
        self._publish_measurement(
            actor, case,
            record_type=CancerRecordType.TREATMENT_SESSION,
            record_id=session.id,
            effective_at=session.actual_at or session.scheduled_at,
            verification_status=VerificationStatus.CLINICIAN_VERIFIED,
        )
        return TreatmentSessionDTO.model_validate(session)

    # ----------------------------------------------------------------------------------------
    # Symptom reports
    # ----------------------------------------------------------------------------------------

    def list_symptoms(
        self,
        condition_case_id: UUID,
        *,
        actor: ActorContext,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[CancerSymptomReportDTO]:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.VIEW, resource_type=CancerResource.SYMPTOM_REPORT
        )
        where = CancerSymptomReport.condition_case_id == case.id
        stmt = (
            select(CancerSymptomReport)
            .where(where)
            .order_by(CancerSymptomReport.created_at.desc())
        )
        count = select(func.count()).select_from(CancerSymptomReport).where(where)
        return self._paginate(stmt, count, CancerSymptomReportDTO, limit=limit, offset=offset)

    def create_symptom(
        self,
        condition_case_id: UUID,
        payload: CancerSymptomReportCreate,
        *,
        actor: ActorContext,
    ) -> CancerSymptomReportDTO:
        """Store a reported side effect. Provenance is derived from the verified actor role."""
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.RECORD_SYMPTOM,
            resource_type=CancerResource.SYMPTOM_REPORT, allowed_roles=SYMPTOM_REPORTERS,
        )
        self._assert_case_open(case)

        verification = (
            VerificationStatus.CLINICIAN_VERIFIED
            if actor.active_role == ActorRole.CLINICIAN
            else VerificationStatus.SELF_REPORTED
        )
        report = CancerSymptomReport(
            condition_case_id=case.id,
            patient_id=case.patient_id,
            symptom_name=payload.symptom_name,
            severity_grade=payload.severity_grade,
            onset_at=payload.onset_at,
            patient_note=payload.patient_note,
            verification_status=verification.value,
            recorded_by_user_id=actor.user_id,
            recorded_by_role=actor.active_role.value,
        )
        self._db.add(report)
        self._db.commit()
        self._db.refresh(report)
        self._publish_measurement(
            actor, case,
            record_type=CancerRecordType.SYMPTOM_REPORT,
            record_id=report.id,
            effective_at=payload.onset_at or report.created_at,
            verification_status=verification,
        )
        return CancerSymptomReportDTO.model_validate(report)

    # ----------------------------------------------------------------------------------------
    # Follow-ups
    # ----------------------------------------------------------------------------------------

    def list_follow_ups(
        self,
        condition_case_id: UUID,
        *,
        actor: ActorContext,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[OncologyFollowUpDTO]:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.VIEW, resource_type=CancerResource.FOLLOW_UP
        )
        where = OncologyFollowUp.condition_case_id == case.id
        stmt = select(OncologyFollowUp).where(where).order_by(OncologyFollowUp.due_date.asc())
        count = select(func.count()).select_from(OncologyFollowUp).where(where)
        return self._paginate(stmt, count, OncologyFollowUpDTO, limit=limit, offset=offset)

    def create_follow_up(
        self,
        condition_case_id: UUID,
        payload: OncologyFollowUpCreate,
        *,
        actor: ActorContext,
    ) -> OncologyFollowUpDTO:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor, case, action=CancerAction.FOLLOW_UP_CREATE,
            resource_type=CancerResource.FOLLOW_UP, allowed_roles=CLINICIAN_ONLY,
        )
        self._assert_case_open(case)

        follow_up = OncologyFollowUp(
            condition_case_id=case.id,
            patient_id=case.patient_id,
            due_date=payload.due_date,
            requested_tests=list(payload.requested_tests),
            pending_result=payload.pending_result,
            owner_user_id=payload.owner_user_id or actor.user_id,
            care_task_id=payload.care_task_id,
        )
        self._db.add(follow_up)
        self._db.commit()
        self._db.refresh(follow_up)
        self._publish_measurement(
            actor, case,
            record_type=CancerRecordType.FOLLOW_UP,
            record_id=follow_up.id,
            effective_at=follow_up.created_at,
            verification_status=VerificationStatus.CLINICIAN_VERIFIED,
        )
        return OncologyFollowUpDTO.model_validate(follow_up)

    # ----------------------------------------------------------------------------------------
    # CancerServiceProtocol (interfaces.py) — callers authorize DataCategory.CANCER first
    # ----------------------------------------------------------------------------------------

    def _upcoming_sessions(self, case_id: UUID) -> list[TreatmentSession]:
        rows = self._db.execute(
            select(TreatmentSession).where(
                TreatmentSession.condition_case_id == case_id,
                TreatmentSession.status.in_([s.value for s in SESSION_UPCOMING_STATUSES]),
            )
        ).scalars().all()
        now = utc_now()
        upcoming = [row for row in rows if ensure_utc(row.scheduled_at) >= now]
        return sorted(upcoming, key=lambda row: ensure_utc(row.scheduled_at))

    def list_upcoming_sessions(self, condition_case_id: UUID) -> list[TreatmentSessionDTO]:
        case = self._load_case(condition_case_id)
        return [TreatmentSessionDTO.model_validate(row) for row in self._upcoming_sessions(case.id)]

    def get_case_summary(self, condition_case_id: UUID) -> CancerSummaryDTO:
        case = self._load_case(condition_case_id)
        profile = self._db.get(CancerCase, case.id)

        plans = self._db.execute(
            select(TreatmentPlan)
            .where(TreatmentPlan.condition_case_id == case.id)
            .options(selectinload(TreatmentPlan.cycles))
            .order_by(TreatmentPlan.created_at.desc())
        ).scalars().all()
        plan_summaries = [
            TreatmentPlanSummaryDTO(
                treatment_plan_id=plan.id,
                regimen_name=plan.regimen_name,
                protocol_ref=plan.protocol_ref,
                status=TreatmentPlanStatus(plan.status),
                planned_cycles=plan.planned_cycles,
                completed_cycles=sum(
                    1 for c in plan.cycles if c.status == ChemoCycleStatus.COMPLETED.value
                ),
                start_date=plan.start_date,
            )
            for plan in plans
        ]

        upcoming = self._upcoming_sessions(case.id)
        pending_follow_ups = int(
            self._db.execute(
                select(func.count())
                .select_from(OncologyFollowUp)
                .where(
                    OncologyFollowUp.condition_case_id == case.id,
                    OncologyFollowUp.pending_result.is_(True),
                )
            ).scalar_one()
        )
        recent_symptoms = self._db.execute(
            select(CancerSymptomReport)
            .where(CancerSymptomReport.condition_case_id == case.id)
            .order_by(CancerSymptomReport.created_at.desc())
            .limit(RECENT_SYMPTOMS_IN_SUMMARY)
        ).scalars().all()

        return CancerSummaryDTO(
            condition_case_id=case.id,
            patient_id=case.patient_id,
            case_status=case.status,
            profile_status="recorded" if profile is not None else "pending",
            profile=CancerProfileDTO.model_validate(profile) if profile is not None else None,
            treatment_plans=plan_summaries,
            next_session_at=upcoming[0].scheduled_at if upcoming else None,
            pending_follow_ups=pending_follow_ups,
            recent_symptom_reports=[
                CancerSymptomReportDTO.model_validate(row) for row in recent_symptoms
            ],
            generated_at=utc_now(),
        )
