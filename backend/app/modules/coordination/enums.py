"""Coordination-local enums, the CareTask state machine and who may drive each transition.

`CareTaskStatus` itself is a shared canonical enum (`app.shared.enums`). Everything else here is
internal to the `coordination` schema.

Safety rule (AGENTS.md rule 4 — safe uncertainty): there is deliberately no "missed", "late" or
"non_compliant" status anywhere in this module. A task whose due date passes without confirmation
becomes `status_unknown`, which means "we do not know whether this happened", never "the patient
failed to do it". Only the system sets `status_unknown`; no human can assign it by hand.
"""

from enum import Enum

from app.shared.enums import ActorRole, CareTaskStatus
from app.shared.errors import ErrorCode, WaselCareError


class CarePlanStatus(str, Enum):
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class CareTaskType(str, Enum):
    FOLLOW_UP_VISIT = "follow_up_visit"
    LAB_TEST = "lab_test"
    IMAGING = "imaging"
    MEDICATION_REVIEW = "medication_review"
    REFERRAL_FOLLOW_UP = "referral_follow_up"
    PATIENT_EDUCATION = "patient_education"
    OTHER = "other"


class TaskSourceModule(str, Enum):
    """Where a CareTask came from. Used as the idempotency key with `source_id`."""

    MANUAL = "manual"
    CANCER = "cancer"
    DIABETES = "diabetes"
    DOCUMENT_FACT = "document_fact"


class AppointmentChannel(str, Enum):
    IN_PERSON = "in_person"
    TELEHEALTH = "telehealth"


class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ReferralStatus(str, Enum):
    REQUESTED = "requested"
    ACCEPTED = "accepted"
    COMPLETED = "completed"
    DECLINED = "declined"
    CANCELLED = "cancelled"


class TestOrderStatus(str, Enum):
    __test__ = False  # not a pytest test class despite the name

    REQUESTED = "requested"
    RESULT_RECEIVED = "result_received"
    CANCELLED = "cancelled"


class NotificationChannel(str, Enum):
    IN_APP = "in_app"
    SMS = "sms"
    EMAIL = "email"


class NotificationDeliveryStatus(str, Enum):
    QUEUED = "queued"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"


OPEN_TASK_STATUSES: frozenset[CareTaskStatus] = frozenset(
    {CareTaskStatus.PENDING, CareTaskStatus.IN_PROGRESS, CareTaskStatus.STATUS_UNKNOWN}
)
"""Statuses that still need a human to act or confirm."""

OVERDUE_ELIGIBLE_STATUSES: frozenset[CareTaskStatus] = frozenset(
    {CareTaskStatus.PENDING, CareTaskStatus.IN_PROGRESS}
)
"""Statuses the overdue evaluator may move to `status_unknown`."""

TASK_TRANSITIONS: dict[CareTaskStatus, frozenset[CareTaskStatus]] = {
    CareTaskStatus.PENDING: frozenset(
        {
            CareTaskStatus.IN_PROGRESS,
            CareTaskStatus.COMPLETED,
            CareTaskStatus.CANCELLED,
            CareTaskStatus.STATUS_UNKNOWN,
        }
    ),
    CareTaskStatus.IN_PROGRESS: frozenset(
        {
            CareTaskStatus.PENDING,
            CareTaskStatus.COMPLETED,
            CareTaskStatus.CANCELLED,
            CareTaskStatus.STATUS_UNKNOWN,
        }
    ),
    CareTaskStatus.STATUS_UNKNOWN: frozenset(
        {
            CareTaskStatus.PENDING,
            CareTaskStatus.IN_PROGRESS,
            CareTaskStatus.COMPLETED,
            CareTaskStatus.CANCELLED,
        }
    ),
    CareTaskStatus.COMPLETED: frozenset(),
    CareTaskStatus.CANCELLED: frozenset(),
}

SYSTEM_ONLY_TASK_STATUSES: frozenset[CareTaskStatus] = frozenset({CareTaskStatus.STATUS_UNKNOWN})

ROLE_TASK_TARGETS: dict[ActorRole, frozenset[CareTaskStatus]] = {
    # Clinicians run the plan: they may re-open, progress, complete or cancel.
    ActorRole.CLINICIAN: frozenset(
        {
            CareTaskStatus.PENDING,
            CareTaskStatus.IN_PROGRESS,
            CareTaskStatus.COMPLETED,
            CareTaskStatus.CANCELLED,
        }
    ),
    # Patients (and caregivers holding `manage_care_tasks`) can only report progress.
    ActorRole.PATIENT: frozenset({CareTaskStatus.IN_PROGRESS, CareTaskStatus.COMPLETED}),
    ActorRole.CAREGIVER: frozenset({CareTaskStatus.IN_PROGRESS, CareTaskStatus.COMPLETED}),
}


def assert_task_transition(current: CareTaskStatus, target: CareTaskStatus) -> None:
    """Raise `400 INVALID_STATE_TRANSITION` unless `current -> target` is allowed."""
    if target not in TASK_TRANSITIONS[current]:
        raise WaselCareError(
            status_code=400,
            code=ErrorCode.INVALID_STATE_TRANSITION,
            message=f"A care task cannot move from '{current.value}' to '{target.value}'.",
            details={"from": current.value, "to": target.value},
        )


def assert_role_may_set(role: ActorRole, target: CareTaskStatus) -> None:
    """Raise `403 ACCESS_DENIED_SCOPE` when `role` may not set `target` by hand."""
    if target in SYSTEM_ONLY_TASK_STATUSES or target not in ROLE_TASK_TARGETS.get(
        role, frozenset()
    ):
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_SCOPE,
            message=f"Role '{role.value}' cannot set a care task to '{target.value}'.",
            details={"active_role": role.value, "requested_status": target.value},
        )
