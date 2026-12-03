"""Cancer-module-local status enums and explicit state-transition tables.

These statuses are internal to the `cancer` schema (they are not shared canonical enums in
`app/shared/enums.py`). Transitions are only ever applied by an explicit clinician action;
nothing in this module advances a status automatically.

Safety note: there is deliberately no "missed" session status. A session whose outcome is not
confirmed is recorded as `status_unknown` so the platform never infers patient non-compliance
(AGENTS.md rule 4 — safe uncertainty).
"""

from enum import Enum

from app.shared.errors import ErrorCode, WaselCareError


class TreatmentPlanStatus(str, Enum):
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    DISCONTINUED = "discontinued"


class ChemoCycleStatus(str, Enum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    DELAYED = "delayed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TreatmentSessionStatus(str, Enum):
    SCHEDULED = "scheduled"
    POSTPONED = "postponed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    STATUS_UNKNOWN = "status_unknown"


class CancerRecordType(str, Enum):
    """`record_type` values used in `ConditionMeasurementRecorded` payloads."""

    TREATMENT_SESSION = "treatment_session"
    SYMPTOM_REPORT = "symptom_report"
    FOLLOW_UP = "follow_up"


CYCLE_TRANSITIONS: dict[ChemoCycleStatus, frozenset[ChemoCycleStatus]] = {
    ChemoCycleStatus.PLANNED: frozenset(
        {ChemoCycleStatus.IN_PROGRESS, ChemoCycleStatus.DELAYED, ChemoCycleStatus.CANCELLED}
    ),
    ChemoCycleStatus.DELAYED: frozenset(
        {ChemoCycleStatus.PLANNED, ChemoCycleStatus.IN_PROGRESS, ChemoCycleStatus.CANCELLED}
    ),
    ChemoCycleStatus.IN_PROGRESS: frozenset(
        {ChemoCycleStatus.COMPLETED, ChemoCycleStatus.DELAYED, ChemoCycleStatus.CANCELLED}
    ),
    ChemoCycleStatus.COMPLETED: frozenset(),
    ChemoCycleStatus.CANCELLED: frozenset(),
}

SESSION_TRANSITIONS: dict[TreatmentSessionStatus, frozenset[TreatmentSessionStatus]] = {
    TreatmentSessionStatus.SCHEDULED: frozenset(
        {
            TreatmentSessionStatus.COMPLETED,
            TreatmentSessionStatus.POSTPONED,
            TreatmentSessionStatus.CANCELLED,
            TreatmentSessionStatus.STATUS_UNKNOWN,
        }
    ),
    TreatmentSessionStatus.POSTPONED: frozenset(
        {
            TreatmentSessionStatus.SCHEDULED,
            TreatmentSessionStatus.CANCELLED,
            TreatmentSessionStatus.STATUS_UNKNOWN,
        }
    ),
    TreatmentSessionStatus.STATUS_UNKNOWN: frozenset(
        {
            TreatmentSessionStatus.COMPLETED,
            TreatmentSessionStatus.SCHEDULED,
            TreatmentSessionStatus.CANCELLED,
        }
    ),
    TreatmentSessionStatus.COMPLETED: frozenset(),
    TreatmentSessionStatus.CANCELLED: frozenset(),
}

#: Statuses a session may be created with (retroactive entry of a completed session is allowed).
SESSION_INITIAL_STATUSES: frozenset[TreatmentSessionStatus] = frozenset(
    {TreatmentSessionStatus.SCHEDULED, TreatmentSessionStatus.COMPLETED}
)

#: Sessions still expected to happen (used by `list_upcoming_sessions`).
SESSION_UPCOMING_STATUSES: frozenset[TreatmentSessionStatus] = frozenset(
    {TreatmentSessionStatus.SCHEDULED, TreatmentSessionStatus.POSTPONED}
)


def _invalid(entity: str, current: str, target: str) -> WaselCareError:
    return WaselCareError(
        status_code=400,
        code=ErrorCode.INVALID_STATE_TRANSITION,
        message=f"{entity} cannot move from '{current}' to '{target}'.",
        details={"entity": entity, "from_status": current, "to_status": target},
    )


def assert_cycle_transition(current: ChemoCycleStatus, target: ChemoCycleStatus) -> None:
    """Raise `INVALID_STATE_TRANSITION` unless `current -> target` is an allowed cycle move."""
    if target not in CYCLE_TRANSITIONS[current]:
        raise _invalid("chemo_cycle", current.value, target.value)


def assert_session_transition(
    current: TreatmentSessionStatus,
    target: TreatmentSessionStatus,
) -> None:
    """Raise `INVALID_STATE_TRANSITION` unless `current -> target` is an allowed session move."""
    if target not in SESSION_TRANSITIONS[current]:
        raise _invalid("treatment_session", current.value, target.value)
