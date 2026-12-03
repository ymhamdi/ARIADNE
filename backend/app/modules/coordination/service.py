"""Care Coordination application service (Member 4).

Request pipeline for every actor-facing method:

1. Module role gate (who may write what) -> 403 `ACCESS_DENIED_ROLE` with a `denied` AuditEvent.
   It runs BEFORE the PolicyEngine so a role-forbidden write is never logged as `allowed`.
2. `PolicyEngine.authorize(...)` with the right `DataCategory` -> relationship, scope and consent
   gates plus an `allowed`/`denied` AuditEvent (Member 1). Pharmacists are always refused here.
3. Patient existence through `PatientCorePort` (404), domain rules, commit.
4. `CareTaskCreated` (identifiers only, no PHI) after commit.

Caregiver vocabulary: a caregiver grant must include `care_tasks` in `data_categories` plus
`view_care_tasks` (read plans, tasks, referrals) and/or `manage_care_tasks` (report progress), or
`appointments` plus `view_appointments`.

Clinical safety: this service never decides anything clinical. It records what clinicians plan,
lets patients report progress, and turns silence into `status_unknown` — never "non-compliant".
"""

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.coordination.enums import (
    OPEN_TASK_STATUSES,
    OVERDUE_ELIGIBLE_STATUSES,
    AppointmentStatus,
    CarePlanStatus,
    CareTaskType,
    NotificationChannel,
    NotificationDeliveryStatus,
    ReferralStatus,
    TaskSourceModule,
    TestOrderStatus,
    assert_role_may_set,
    assert_task_transition,
)
from app.modules.coordination.models import (
    Appointment,
    CarePlan,
    CareTask,
    Notification,
    Referral,
    TestOrderReference,
)
from app.modules.coordination.notifications import NotificationTemplate
from app.modules.coordination.ports import PatientCorePort
from app.modules.coordination.schemas import (
    AppointmentCreate,
    AppointmentDTO,
    CarePlanCreate,
    CarePlanDTO,
    CareTaskCreate,
    CareTaskDTO,
    CareTaskSummaryDTO,
    CareTaskUpdate,
    FollowUpTaskRequest,
    NotificationDTO,
    ReferralCreate,
    ReferralDTO,
    TestOrderCreate,
    TestOrderDTO,
)
from app.security.interfaces import PolicyEngineProtocol
from app.shared.enums import ActorRole, AuditOutcome, CareTaskStatus, DataCategory
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext, BaseDTO, PaginatedResponse
from app.shared.time import ensure_utc, utc_now

EVENT_CARE_TASK_CREATED = "CareTaskCreated"
PRODUCER_MODULE = "coordination"
REMINDER_TEMPLATE = NotificationTemplate.CARE_TASK_DUE_REMINDER.value
REMINDER_LEAD_TIME = timedelta(hours=24)
STATUS_UNKNOWN_NOTE = (
    "Due date passed without a recorded outcome. Follow-up status unknown: "
    "please confirm with the patient or the care team."
)
SYSTEM_REQUEST_ID = "system:overdue-evaluator"

DTO = TypeVar("DTO", bound=BaseDTO)


class CoordinationAction:
    """Action strings passed to `PolicyEngine.authorize` and written to AuditEvents."""

    # Caregiver-grantable actions (must appear in a caregiver grant's `permitted_actions`).
    VIEW_TASKS = "view_care_tasks"
    MANAGE_TASKS = "manage_care_tasks"
    VIEW_APPOINTMENTS = "view_appointments"
    # Professional-only actions.
    PLAN_CREATE = "care_plan.create"
    TASK_CREATE = "care_task.create"
    TASK_UPDATE = "care_task.update"
    TASK_STATUS_CHANGED = "care_task.status_changed"
    TASK_FROM_FOLLOWUP = "care_task.create_from_followup"
    TASK_FLAG_UNKNOWN = "care_task.flag_status_unknown"
    TASK_LIST_OPEN = "care_task.list_open"
    APPOINTMENT_CREATE = "appointment.create"
    REFERRAL_CREATE = "referral.create"
    TEST_ORDER_CREATE = "test_order.create"
    TEST_RESULT_LINK = "test_order.link_result"


class CoordinationResource:
    CARE_PLAN = "care_plan"
    CARE_TASK = "care_task"
    APPOINTMENT = "appointment"
    REFERRAL = "referral"
    TEST_ORDER = "test_order"


CLINICIAN_ONLY = frozenset({ActorRole.CLINICIAN})
APPOINTMENT_WRITERS = frozenset({ActorRole.CLINICIAN, ActorRole.CLINIC_STAFF})
TASK_UPDATERS = frozenset({ActorRole.CLINICIAN, ActorRole.PATIENT, ActorRole.CAREGIVER})


class CoordinationService:
    """Implements the REST use cases and `CoordinationServiceProtocol`."""

    def __init__(
        self,
        db: Session,
        *,
        patient_core: PatientCorePort,
        policy: PolicyEngineProtocol,
        audit: AuditServiceProtocol,
        event_bus: EventBusProtocol,
    ) -> None:
        self._db = db
        self._patient_core = patient_core
        self._policy = policy
        self._audit = audit
        self._event_bus = event_bus

    # =========================================================================================
    # Care plans
    # =========================================================================================

    def create_care_plan(
        self, patient_id: UUID, payload: CarePlanCreate, *, actor: ActorContext
    ) -> CarePlanDTO:
        action, resource = CoordinationAction.PLAN_CREATE, CoordinationResource.CARE_PLAN
        self._require_role(actor, CLINICIAN_ONLY, patient_id=patient_id, action=action,
                           resource_type=resource)
        self._authorize(actor, patient_id, action, DataCategory.CARE_TASKS, resource)
        self._require_patient(patient_id)

        start = payload.start_date or utc_now().date()
        if payload.review_date is not None and payload.review_date < start:
            raise _validation("review_date must be on or after the plan start date.")

        plan = CarePlan(
            patient_id=patient_id,
            condition_case_id=payload.condition_case_id,
            title=payload.title,
            goal_summary=payload.goal_summary,
            status=CarePlanStatus.ACTIVE.value,
            start_date=start,
            review_date=payload.review_date,
            **_authorship(actor),
        )
        self._db.add(plan)
        self._db.commit()
        self._db.refresh(plan)
        return CarePlanDTO.model_validate(plan)

    def list_care_plans(
        self, patient_id: UUID, *, actor: ActorContext, limit: int = 20, offset: int = 0
    ) -> PaginatedResponse[CarePlanDTO]:
        self._authorize(actor, patient_id, CoordinationAction.VIEW_TASKS,
                        DataCategory.CARE_TASKS, CoordinationResource.CARE_PLAN)
        self._require_patient(patient_id)
        stmt = (
            select(CarePlan)
            .where(CarePlan.patient_id == patient_id)
            .order_by(CarePlan.created_at.desc())
        )
        return self._page(stmt, CarePlanDTO, limit, offset)

    # =========================================================================================
    # Care tasks
    # =========================================================================================

    def create_care_task(
        self, patient_id: UUID, payload: CareTaskCreate, *, actor: ActorContext
    ) -> CareTaskDTO:
        action, resource = CoordinationAction.TASK_CREATE, CoordinationResource.CARE_TASK
        self._require_role(actor, CLINICIAN_ONLY, patient_id=patient_id, action=action,
                           resource_type=resource)
        self._authorize(actor, patient_id, action, DataCategory.CARE_TASKS, resource)
        self._require_patient(patient_id)

        condition_case_id = payload.condition_case_id
        if payload.care_plan_id is not None:
            plan = self._db.get(CarePlan, payload.care_plan_id)
            if plan is None or plan.patient_id != patient_id:
                raise _not_found("Care plan not found for this patient.")
            if plan.status != CarePlanStatus.ACTIVE.value:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.INVALID_STATE_TRANSITION,
                    message="Tasks can only be added to an active care plan.",
                    details={"care_plan_status": plan.status},
                )
            condition_case_id = condition_case_id or plan.condition_case_id

        task = CareTask(
            patient_id=patient_id,
            care_plan_id=payload.care_plan_id,
            condition_case_id=condition_case_id,
            task_type=payload.task_type.value,
            title=payload.title,
            description=payload.description,
            due_at=self._future_or_none(payload.due_at, field="due_at"),
            assigned_to_user_id=payload.assigned_to_user_id,
            status=CareTaskStatus.PENDING.value,
            source_module=TaskSourceModule.MANUAL.value,
            **_authorship(actor),
        )
        self._db.add(task)
        self._db.flush()
        self._queue_reminder(task)
        self._db.commit()
        self._db.refresh(task)
        self._publish_task_created(task, actor)
        return CareTaskDTO.model_validate(task)

    def list_care_tasks(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
        status: CareTaskStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[CareTaskDTO]:
        self._authorize(actor, patient_id, CoordinationAction.VIEW_TASKS,
                        DataCategory.CARE_TASKS, CoordinationResource.CARE_TASK)
        self._require_patient(patient_id)
        self._flag_overdue(patient_id, utc_now(), request_id=actor.request_id)

        stmt = select(CareTask).where(CareTask.patient_id == patient_id)
        if status is not None:
            stmt = stmt.where(CareTask.status == status.value)
        stmt = stmt.order_by(
            CareTask.due_at.is_(None), CareTask.due_at.asc(), CareTask.created_at.asc()
        )
        return self._page(stmt, CareTaskDTO, limit, offset)

    def update_care_task(
        self, task_id: UUID, payload: CareTaskUpdate, *, actor: ActorContext
    ) -> CareTaskDTO:
        task = self._db.get(CareTask, task_id)
        if task is None:
            raise _not_found("Care task not found.")

        resource = CoordinationResource.CARE_TASK
        self._require_role(actor, TASK_UPDATERS, patient_id=task.patient_id,
                           action=CoordinationAction.TASK_UPDATE, resource_type=resource,
                           resource_id=str(task.id))
        action = (
            CoordinationAction.MANAGE_TASKS
            if actor.active_role == ActorRole.CAREGIVER
            else CoordinationAction.TASK_UPDATE
        )
        self._authorize(actor, task.patient_id, action, DataCategory.CARE_TASKS, resource,
                        resource_id=str(task.id))

        now = utc_now()
        current = CareTaskStatus(task.status)
        target = payload.status
        new_due_at: datetime | None = None

        if payload.due_at is not None:
            if actor.active_role != ActorRole.CLINICIAN:
                raise WaselCareError(
                    status_code=403,
                    code=ErrorCode.ACCESS_DENIED_SCOPE,
                    message="Only a clinician can re-schedule a care task.",
                    details={"active_role": actor.active_role.value},
                )
            new_due_at = self._future_or_none(payload.due_at, field="due_at")
            # Re-scheduling a task whose outcome was unknown re-opens it.
            if target is None and current == CareTaskStatus.STATUS_UNKNOWN:
                target = CareTaskStatus.PENDING

        if target is not None:
            if target == current:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.INVALID_STATE_TRANSITION,
                    message=f"The care task is already '{current.value}'.",
                )
            assert_role_may_set(actor.active_role, target)
            assert_task_transition(current, target)
            effective_due = new_due_at or (ensure_utc(task.due_at) if task.due_at else None)
            if (
                current == CareTaskStatus.STATUS_UNKNOWN
                and target in OVERDUE_ELIGIBLE_STATUSES
                and effective_due is not None
                and effective_due <= now
            ):
                raise _validation(
                    "Re-opening a task whose status is unknown needs a new future due_at.",
                    field="due_at",
                )

        if new_due_at is not None:
            task.due_at = new_due_at
        if payload.status_note is not None:
            task.status_note = payload.status_note
        if target is not None:
            task.status = target.value
            task.status_changed_at = now
            task.status_changed_by_user_id = actor.user_id
            if target != CareTaskStatus.STATUS_UNKNOWN and payload.status_note is None:
                task.status_note = None
            if target == CareTaskStatus.COMPLETED:
                task.completed_at = now

        if target in (CareTaskStatus.COMPLETED, CareTaskStatus.CANCELLED):
            self._cancel_reminders(task.id)
        elif new_due_at is not None:
            self._cancel_reminders(task.id)
            self._queue_reminder(task)

        self._record(
            actor,
            patient_id=task.patient_id,
            action=CoordinationAction.TASK_STATUS_CHANGED,
            resource_type=resource,
            resource_id=str(task.id),
            metadata={
                "from": current.value,
                "to": target.value if target else current.value,
                "rescheduled": new_due_at is not None,
            },
        )
        self._db.commit()
        self._db.refresh(task)
        return CareTaskDTO.model_validate(task)

    # =========================================================================================
    # Appointments
    # =========================================================================================

    def create_appointment(
        self, patient_id: UUID, payload: AppointmentCreate, *, actor: ActorContext
    ) -> AppointmentDTO:
        action, resource = CoordinationAction.APPOINTMENT_CREATE, CoordinationResource.APPOINTMENT
        self._require_role(actor, APPOINTMENT_WRITERS, patient_id=patient_id, action=action,
                           resource_type=resource)
        self._authorize(actor, patient_id, action, DataCategory.APPOINTMENTS, resource)
        self._require_patient(patient_id)

        start_at = self._future_or_none(payload.start_at, field="start_at")
        clinician_id = payload.clinician_user_id
        if clinician_id is None and actor.active_role == ActorRole.CLINICIAN:
            clinician_id = actor.user_id

        appointment = Appointment(
            patient_id=patient_id,
            clinician_user_id=clinician_id,
            condition_case_id=payload.condition_case_id,
            start_at=start_at,
            duration_minutes=payload.duration_minutes,
            channel=payload.channel.value,
            location=payload.location,
            reason=payload.reason,
            status=AppointmentStatus.SCHEDULED.value,
            **_authorship(actor),
        )
        self._db.add(appointment)
        self._db.commit()
        self._db.refresh(appointment)
        return AppointmentDTO.model_validate(appointment)

    def list_appointments(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
        upcoming_only: bool = False,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[AppointmentDTO]:
        self._authorize(actor, patient_id, CoordinationAction.VIEW_APPOINTMENTS,
                        DataCategory.APPOINTMENTS, CoordinationResource.APPOINTMENT)
        self._require_patient(patient_id)
        stmt = select(Appointment).where(Appointment.patient_id == patient_id)
        if upcoming_only:
            stmt = stmt.where(
                Appointment.start_at >= utc_now(),
                Appointment.status.in_(
                    [AppointmentStatus.SCHEDULED.value, AppointmentStatus.CONFIRMED.value]
                ),
            )
        stmt = stmt.order_by(Appointment.start_at.asc())
        return self._page(stmt, AppointmentDTO, limit, offset)

    # =========================================================================================
    # Referrals
    # =========================================================================================

    def create_referral(
        self, patient_id: UUID, payload: ReferralCreate, *, actor: ActorContext
    ) -> ReferralDTO:
        action, resource = CoordinationAction.REFERRAL_CREATE, CoordinationResource.REFERRAL
        self._require_role(actor, CLINICIAN_ONLY, patient_id=patient_id, action=action,
                           resource_type=resource)
        self._authorize(actor, patient_id, action, DataCategory.CARE_TASKS, resource)
        self._require_patient(patient_id)

        follow_up_due = self._future_or_none(payload.follow_up_due_at, field="follow_up_due_at")
        referral = Referral(
            patient_id=patient_id,
            referring_clinician_id=actor.user_id,
            target_specialty=payload.target_specialty,
            destination_org_id=payload.destination_org_id,
            condition_case_id=payload.condition_case_id,
            reason=payload.reason,
            status=ReferralStatus.REQUESTED.value,
            **_authorship(actor),
        )
        self._db.add(referral)
        self._db.flush()

        task: CareTask | None = None
        if follow_up_due is not None:
            task = CareTask(
                patient_id=patient_id,
                condition_case_id=payload.condition_case_id,
                task_type=CareTaskType.REFERRAL_FOLLOW_UP.value,
                title=f"Specialist visit: {payload.target_specialty}",
                description="Created with the referral. Confirm once the visit has happened.",
                due_at=follow_up_due,
                assigned_to_user_id=self._patient_core.get_patient_user_id(patient_id),
                status=CareTaskStatus.PENDING.value,
                source_module=TaskSourceModule.MANUAL.value,
                source_id=referral.id,
                **_authorship(actor),
            )
            self._db.add(task)
            self._db.flush()
            referral.follow_up_task_id = task.id
            self._queue_reminder(task)

        self._db.commit()
        self._db.refresh(referral)
        if task is not None:
            self._db.refresh(task)
            self._publish_task_created(task, actor)
        return ReferralDTO.model_validate(referral)

    def list_referrals(
        self, patient_id: UUID, *, actor: ActorContext, limit: int = 20, offset: int = 0
    ) -> PaginatedResponse[ReferralDTO]:
        self._authorize(actor, patient_id, CoordinationAction.VIEW_TASKS,
                        DataCategory.CARE_TASKS, CoordinationResource.REFERRAL)
        self._require_patient(patient_id)
        stmt = (
            select(Referral)
            .where(Referral.patient_id == patient_id)
            .order_by(Referral.created_at.desc())
        )
        return self._page(stmt, ReferralDTO, limit, offset)

    # =========================================================================================
    # Test orders (service-level until the REST contract is agreed)
    # =========================================================================================

    def create_test_order(
        self, patient_id: UUID, payload: TestOrderCreate, *, actor: ActorContext
    ) -> TestOrderDTO:
        action, resource = CoordinationAction.TEST_ORDER_CREATE, CoordinationResource.TEST_ORDER
        self._require_role(actor, CLINICIAN_ONLY, patient_id=patient_id, action=action,
                           resource_type=resource)
        self._authorize(actor, patient_id, action, DataCategory.CARE_TASKS, resource)
        self._require_patient(patient_id)

        order = TestOrderReference(
            patient_id=patient_id,
            requested_by_user_id=actor.user_id,
            test_name=payload.test_name,
            requested_at=utc_now(),
            status=TestOrderStatus.REQUESTED.value,
            **_authorship(actor),
        )
        self._db.add(order)
        self._db.flush()
        task = CareTask(
            patient_id=patient_id,
            task_type=CareTaskType.LAB_TEST.value,
            title=f"Test: {payload.test_name}",
            description="Upload or share the result once available.",
            due_at=self._future_or_none(payload.due_at, field="due_at"),
            assigned_to_user_id=self._patient_core.get_patient_user_id(patient_id),
            status=CareTaskStatus.PENDING.value,
            source_module=TaskSourceModule.MANUAL.value,
            source_id=order.id,
            **_authorship(actor),
        )
        self._db.add(task)
        self._db.flush()
        order.care_task_id = task.id
        self._queue_reminder(task)
        self._db.commit()
        self._db.refresh(order)
        self._db.refresh(task)
        self._publish_task_created(task, actor)
        return TestOrderDTO.model_validate(order)

    def record_test_result(
        self, test_order_id: UUID, result_document_id: UUID, *, actor: ActorContext
    ) -> TestOrderDTO:
        order = self._db.get(TestOrderReference, test_order_id)
        if order is None:
            raise _not_found("Test order not found.")
        if order.status != TestOrderStatus.REQUESTED.value:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message=f"Test order is already '{order.status}'.",
            )
        order.status = TestOrderStatus.RESULT_RECEIVED.value
        order.result_document_id = result_document_id

        task = self._db.get(CareTask, order.care_task_id) if order.care_task_id else None
        if task is not None and task.status not in (
            CareTaskStatus.COMPLETED.value,
            CareTaskStatus.CANCELLED.value,
        ):
            now = utc_now()
            task.status = CareTaskStatus.COMPLETED.value
            task.completed_at = now
            task.status_changed_at = now
            task.status_changed_by_user_id = actor.user_id
            task.status_note = "Result document received."
            self._cancel_reminders(task.id)

        self._record(
            actor,
            patient_id=order.patient_id,
            action=CoordinationAction.TEST_RESULT_LINK,
            resource_type=CoordinationResource.TEST_ORDER,
            resource_id=str(order.id),
            metadata={"result_document_id": str(result_document_id)},
        )
        self._db.commit()
        self._db.refresh(order)
        return TestOrderDTO.model_validate(order)

    # =========================================================================================
    # CoordinationServiceProtocol (system-level; callers have already authorized)
    # =========================================================================================

    def list_patient_care_tasks(
        self,
        patient_id: UUID,
        *,
        statuses: set[CareTaskStatus] | None = None,
        limit: int = 100,
    ) -> list[CareTaskDTO]:
        self._flag_overdue(patient_id, utc_now(), request_id=SYSTEM_REQUEST_ID)
        stmt = select(CareTask).where(CareTask.patient_id == patient_id)
        if statuses:
            stmt = stmt.where(CareTask.status.in_([s.value for s in statuses]))
        stmt = stmt.order_by(
            CareTask.due_at.is_(None), CareTask.due_at.asc(), CareTask.created_at.asc()
        ).limit(limit)
        return [CareTaskDTO.model_validate(t) for t in self._db.execute(stmt).scalars()]

    def list_open_tasks(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
        limit: int = 50,
    ) -> list[CareTaskSummaryDTO]:
        # Pharmacists never see care tasks, whatever scope a caller computed for them.
        if (
            actor.active_role == ActorRole.PHARMACIST
            or DataCategory.CARE_TASKS not in allowed_categories
        ):
            return []
        self._flag_overdue(patient_id, utc_now(), request_id=actor.request_id)
        stmt = (
            select(CareTask)
            .where(
                CareTask.patient_id == patient_id,
                CareTask.status.in_([s.value for s in OPEN_TASK_STATUSES]),
            )
            .order_by(CareTask.due_at.is_(None), CareTask.due_at.asc(), CareTask.created_at.asc())
            .limit(limit)
        )
        tasks = [
            CareTaskSummaryDTO(
                care_task_id=task.id,
                title=task.title,
                status=CareTaskStatus(task.status),
                due_at=task.due_at,
                condition_case_id=task.condition_case_id,
            )
            for task in self._db.execute(stmt).scalars()
        ]
        self._record(
            actor,
            patient_id=patient_id,
            action=CoordinationAction.TASK_LIST_OPEN,
            resource_type=CoordinationResource.CARE_TASK,
            resource_id=None,
            metadata={"returned": len(tasks)},
        )
        return tasks

    def create_care_task_from_followup(
        self, request: FollowUpTaskRequest, *, actor: ActorContext
    ) -> CareTaskDTO:
        if actor.active_role != ActorRole.CLINICIAN:
            raise self._deny_role(
                actor,
                CLINICIAN_ONLY,
                patient_id=request.patient_id,
                action=CoordinationAction.TASK_FROM_FOLLOWUP,
                resource_type=CoordinationResource.CARE_TASK,
                resource_id=None,
            )
        existing = self._find_by_source(request.source_module, request.source_id)
        if existing is not None:
            return CareTaskDTO.model_validate(existing)
        self._require_patient(request.patient_id)

        task = CareTask(
            patient_id=request.patient_id,
            condition_case_id=request.condition_case_id,
            task_type=request.task_type.value,
            title=request.title,
            description=request.description,
            due_at=ensure_utc(request.due_at) if request.due_at else None,
            assigned_to_user_id=request.assigned_to_user_id,
            status=CareTaskStatus.PENDING.value,
            source_module=request.source_module.value,
            source_id=request.source_id,
            **_authorship(actor),
        )
        self._db.add(task)
        try:
            self._db.flush()
        except IntegrityError:
            # A concurrent replay of the same follow-up won the race: return its task.
            self._db.rollback()
            winner = self._find_by_source(request.source_module, request.source_id)
            if winner is None:
                raise
            return CareTaskDTO.model_validate(winner)

        self._queue_reminder(task)
        self._record(
            actor,
            patient_id=request.patient_id,
            action=CoordinationAction.TASK_FROM_FOLLOWUP,
            resource_type=CoordinationResource.CARE_TASK,
            resource_id=str(task.id),
            metadata={"source_module": request.source_module.value},
        )
        self._db.commit()
        self._db.refresh(task)
        self._publish_task_created(task, actor)
        return CareTaskDTO.model_validate(task)

    def detect_overdue_tasks(
        self, patient_id: UUID, *, now: datetime | None = None
    ) -> list[CareTaskDTO]:
        self._flag_overdue(patient_id, now or utc_now(), request_id=SYSTEM_REQUEST_ID)
        stmt = (
            select(CareTask)
            .where(
                CareTask.patient_id == patient_id,
                CareTask.status == CareTaskStatus.STATUS_UNKNOWN.value,
            )
            .order_by(CareTask.due_at.asc())
        )
        return [CareTaskDTO.model_validate(t) for t in self._db.execute(stmt).scalars()]

    def list_upcoming_appointments(
        self, patient_id: UUID, *, limit: int = 5
    ) -> list[AppointmentDTO]:
        stmt = (
            select(Appointment)
            .where(
                Appointment.patient_id == patient_id,
                Appointment.start_at >= utc_now(),
                Appointment.status.in_(
                    [AppointmentStatus.SCHEDULED.value, AppointmentStatus.CONFIRMED.value]
                ),
            )
            .order_by(Appointment.start_at.asc())
            .limit(limit)
        )
        return [AppointmentDTO.model_validate(a) for a in self._db.execute(stmt).scalars()]

    def list_queued_notifications(self, recipient_user_id: UUID) -> list[NotificationDTO]:
        """Reminder queue for one recipient (consumed by a future delivery worker)."""
        stmt = (
            select(Notification)
            .where(
                Notification.recipient_user_id == recipient_user_id,
                Notification.delivery_status == NotificationDeliveryStatus.QUEUED.value,
            )
            .order_by(Notification.scheduled_at.asc())
        )
        return [NotificationDTO.model_validate(n) for n in self._db.execute(stmt).scalars()]

    # =========================================================================================
    # Internals
    # =========================================================================================

    def sweep_overdue_tasks(self, *, now: datetime | None = None) -> int:
        """Flag overdue tasks of ALL patients (for a scheduled job). Returns how many were flagged.

        Lazily, the same evaluation already runs whenever a patient's tasks are read; the sweep
        makes sure clinicians are told even when nobody opens the list.
        """
        stmt = select(CareTask).where(
            CareTask.status.in_([s.value for s in OVERDUE_ELIGIBLE_STATUSES]),
            CareTask.due_at.is_not(None),
        )
        return self._flag(
            self._db.execute(stmt).scalars().all(), now or utc_now(), request_id=SYSTEM_REQUEST_ID
        )

    def _flag_overdue(self, patient_id: UUID, now: datetime, *, request_id: str) -> None:
        candidates: Sequence[CareTask] = (
            self._db.execute(
                select(CareTask).where(
                    CareTask.patient_id == patient_id,
                    CareTask.status.in_([s.value for s in OVERDUE_ELIGIBLE_STATUSES]),
                    CareTask.due_at.is_not(None),
                )
            )
            .scalars()
            .all()
        )
        self._flag(candidates, now, request_id=request_id)

    def _flag(self, candidates: Sequence[CareTask], now: datetime, *, request_id: str) -> int:
        # Compared in Python so naive SQLite datetimes and aware Postgres ones behave the same.
        flagged = [t for t in candidates if t.due_at is not None and ensure_utc(t.due_at) < now]
        if not flagged:
            return 0
        for task in flagged:
            previous = task.status
            task.status = CareTaskStatus.STATUS_UNKNOWN.value
            task.status_note = STATUS_UNKNOWN_NOTE
            task.status_changed_at = now
            task.status_changed_by_user_id = None  # system, not a person
            # The due-date reminder is stale now; ask for the outcome instead.
            self._cancel_reminders(task.id)
            self._notify_status_unknown(task, now)
            self._audit.record_event(
                AuditEventCreate(
                    patient_id=task.patient_id,
                    action=CoordinationAction.TASK_FLAG_UNKNOWN,
                    resource_type=CoordinationResource.CARE_TASK,
                    resource_id=str(task.id),
                    outcome=AuditOutcome.ALLOWED,
                    request_id=request_id,
                    metadata_json={"from": previous, "to": CareTaskStatus.STATUS_UNKNOWN.value},
                )
            )
        self._db.commit()
        return len(flagged)

    def _notify_status_unknown(self, task: CareTask, now: datetime) -> None:
        """Tell the authoring clinician and ask the patient to confirm. Runs once per flag."""
        recipients: list[tuple[UUID, NotificationTemplate]] = []
        if task.created_by_role == ActorRole.CLINICIAN.value:
            recipients.append(
                (task.created_by_user_id, NotificationTemplate.CARE_TASK_STATUS_UNKNOWN)
            )
        owner = self._patient_core.get_patient_user_id(task.patient_id)
        if owner is not None and owner != task.created_by_user_id:
            recipients.append((owner, NotificationTemplate.CARE_TASK_CONFIRM_OUTCOME))
        for recipient, template in recipients:
            self._db.add(
                Notification(
                    recipient_user_id=recipient,
                    patient_id=task.patient_id,
                    channel=NotificationChannel.IN_APP.value,
                    template_key=template.value,
                    payload_json={"care_task_id": str(task.id)},
                    scheduled_at=now,
                    delivery_status=NotificationDeliveryStatus.QUEUED.value,
                )
            )

    def _queue_reminder(self, task: CareTask) -> None:
        if task.due_at is None:
            return
        recipient = task.assigned_to_user_id or self._patient_core.get_patient_user_id(
            task.patient_id
        )
        if recipient is None:
            return
        due = ensure_utc(task.due_at)
        self._db.add(
            Notification(
                recipient_user_id=recipient,
                patient_id=task.patient_id,
                channel=NotificationChannel.IN_APP.value,
                template_key=REMINDER_TEMPLATE,
                payload_json={"care_task_id": str(task.id)},
                scheduled_at=max(utc_now(), due - REMINDER_LEAD_TIME),
                delivery_status=NotificationDeliveryStatus.QUEUED.value,
            )
        )

    def _cancel_reminders(self, task_id: UUID) -> None:
        queued = self._db.execute(
            select(Notification).where(
                Notification.template_key == REMINDER_TEMPLATE,
                Notification.delivery_status == NotificationDeliveryStatus.QUEUED.value,
            )
        ).scalars()
        for notification in queued:
            if notification.payload_json.get("care_task_id") == str(task_id):
                notification.delivery_status = NotificationDeliveryStatus.CANCELLED.value

    def _find_by_source(self, source_module: TaskSourceModule, source_id: UUID) -> CareTask | None:
        return self._db.execute(
            select(CareTask).where(
                CareTask.source_module == source_module.value,
                CareTask.source_id == source_id,
            )
        ).scalar_one_or_none()

    def _publish_task_created(self, task: CareTask, actor: ActorContext) -> None:
        self._event_bus.publish(
            DomainEvent(
                event_name=EVENT_CARE_TASK_CREATED,
                producer_module=PRODUCER_MODULE,
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=task.patient_id,
                correlation_id=actor.request_id,
                payload={
                    "care_task_id": str(task.id),
                    "care_plan_id": str(task.care_plan_id) if task.care_plan_id else None,
                    "due_at": ensure_utc(task.due_at).isoformat() if task.due_at else None,
                    "assigned_to_user_id": (
                        str(task.assigned_to_user_id) if task.assigned_to_user_id else None
                    ),
                    "condition_case_id": (
                        str(task.condition_case_id) if task.condition_case_id else None
                    ),
                },
            )
        )

    def _authorize(
        self,
        actor: ActorContext,
        patient_id: UUID,
        action: str,
        category: DataCategory,
        resource_type: str,
        *,
        resource_id: str | None = None,
    ) -> None:
        self._policy.authorize(
            actor,
            patient_id=patient_id,
            action=action,
            categories={category},
            resource_type=resource_type,
            resource_id=resource_id,
        )

    def _require_role(
        self,
        actor: ActorContext,
        allowed: frozenset[ActorRole],
        *,
        patient_id: UUID,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
    ) -> None:
        if actor.active_role not in allowed:
            raise self._deny_role(actor, allowed, patient_id=patient_id, action=action,
                                  resource_type=resource_type, resource_id=resource_id)

    def _deny_role(
        self,
        actor: ActorContext,
        allowed: frozenset[ActorRole],
        *,
        patient_id: UUID,
        action: str,
        resource_type: str,
        resource_id: str | None,
    ) -> WaselCareError:
        self._record(
            actor,
            patient_id=patient_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            outcome=AuditOutcome.DENIED,
            metadata={"reason": ErrorCode.ACCESS_DENIED_ROLE.value},
        )
        return WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message=f"Role '{actor.active_role.value}' cannot perform '{action}'.",
            details={
                "active_role": actor.active_role.value,
                "allowed_roles": sorted(r.value for r in allowed),
            },
        )

    def _record(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        resource_type: str,
        resource_id: str | None,
        outcome: AuditOutcome = AuditOutcome.ALLOWED,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        # AuditService commits the shared session itself, so the audit row and the pending
        # domain change are persisted together.
        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=actor.purpose,
                outcome=outcome,
                request_id=actor.request_id,
                metadata_json=metadata,
            )
        )

    def _require_patient(self, patient_id: UUID) -> None:
        if not self._patient_core.patient_exists(patient_id):
            raise _not_found("Patient not found.")

    def _future_or_none(self, value: datetime | None, *, field: str) -> datetime | None:
        if value is None:
            return None
        as_utc = ensure_utc(value)
        if as_utc <= utc_now():
            raise _validation(f"{field} must be in the future.", field=field)
        return as_utc

    def _page(
        self, stmt: Select[Any], dto: type[DTO], limit: int, offset: int
    ) -> PaginatedResponse[DTO]:
        total = int(
            self._db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        )
        rows = self._db.execute(stmt.limit(limit).offset(offset)).scalars().all()
        return PaginatedResponse[dto](  # type: ignore[valid-type]
            items=[dto.model_validate(row) for row in rows],
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(rows) < total,
        )


def _authorship(actor: ActorContext) -> dict[str, Any]:
    return {
        "created_by_user_id": actor.user_id,
        "created_by_role": actor.active_role.value,
        "organization_id": actor.organization_id,
    }


def _not_found(message: str) -> WaselCareError:
    return WaselCareError(status_code=404, code=ErrorCode.RESOURCE_NOT_FOUND, message=message)


def _validation(message: str, *, field: str | None = None) -> WaselCareError:
    return WaselCareError(
        status_code=400,
        code=ErrorCode.VALIDATION_ERROR,
        message=message,
        details={"field": field} if field else {},
    )

