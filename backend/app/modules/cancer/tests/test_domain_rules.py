"""Unit tests: state machines, schema bounds, and no-dosing guarantees (no DB, no HTTP)."""

from datetime import timedelta

import pytest
from pydantic import ValidationError

from app.core.db import Base
from app.modules.cancer import models as _cancer_models  # noqa: F401
from app.modules.cancer.enums import (
    CYCLE_TRANSITIONS,
    SESSION_TRANSITIONS,
    ChemoCycleStatus,
    TreatmentSessionStatus,
    assert_cycle_transition,
    assert_session_transition,
)
from app.modules.cancer.schemas import (
    CancerProfileUpdate,
    CancerSymptomReportCreate,
    TreatmentPlanCreate,
    TreatmentSessionCreate,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.ids import new_uuid
from app.shared.time import utc_now

C = ChemoCycleStatus
S = TreatmentSessionStatus

# ---------------------------------------------------------------------------------------------
# Chemo cycle / treatment session state transitions
# ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (C.PLANNED, C.IN_PROGRESS),
        (C.PLANNED, C.DELAYED),
        (C.DELAYED, C.IN_PROGRESS),
        (C.IN_PROGRESS, C.COMPLETED),
        (C.IN_PROGRESS, C.CANCELLED),
    ],
)
def test_cycle_allowed_transitions(current: C, target: C) -> None:
    assert_cycle_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (C.PLANNED, C.COMPLETED),  # cannot skip in_progress
        (C.COMPLETED, C.IN_PROGRESS),  # terminal
        (C.CANCELLED, C.PLANNED),  # terminal
        (C.IN_PROGRESS, C.PLANNED),
    ],
)
def test_cycle_forbidden_transitions(current: C, target: C) -> None:
    with pytest.raises(WaselCareError) as exc:
        assert_cycle_transition(current, target)
    assert exc.value.status_code == 400
    assert exc.value.code == ErrorCode.INVALID_STATE_TRANSITION
    assert exc.value.details == {
        "entity": "chemo_cycle",
        "from_status": current.value,
        "to_status": target.value,
    }


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (S.SCHEDULED, S.COMPLETED),
        (S.SCHEDULED, S.POSTPONED),
        (S.SCHEDULED, S.STATUS_UNKNOWN),
        (S.POSTPONED, S.SCHEDULED),
        (S.STATUS_UNKNOWN, S.COMPLETED),
    ],
)
def test_session_allowed_transitions(current: S, target: S) -> None:
    assert_session_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (S.COMPLETED, S.SCHEDULED),
        (S.CANCELLED, S.COMPLETED),
        (S.POSTPONED, S.COMPLETED),  # must be rescheduled first
        (S.SCHEDULED, S.SCHEDULED),
    ],
)
def test_session_forbidden_transitions(current: S, target: S) -> None:
    with pytest.raises(WaselCareError) as exc:
        assert_session_transition(current, target)
    assert exc.value.code == ErrorCode.INVALID_STATE_TRANSITION


def test_terminal_states_have_no_exits_and_tables_are_complete() -> None:
    assert set(CYCLE_TRANSITIONS) == set(ChemoCycleStatus)
    assert set(SESSION_TRANSITIONS) == set(TreatmentSessionStatus)
    assert CYCLE_TRANSITIONS[C.COMPLETED] == CYCLE_TRANSITIONS[C.CANCELLED] == frozenset()
    assert SESSION_TRANSITIONS[S.COMPLETED] == SESSION_TRANSITIONS[S.CANCELLED] == frozenset()


def test_no_missed_status_safe_uncertainty() -> None:
    """Unconfirmed sessions are `status_unknown`, never framed as patient non-compliance."""
    values = {s.value for s in TreatmentSessionStatus}
    assert "status_unknown" in values
    assert not any("miss" in v or "no_show" in v for v in values)


# ---------------------------------------------------------------------------------------------
# Symptom severity bounds & provenance spoofing
# ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("grade", [1, 2, 3, 4, 5])
def test_severity_grade_within_bounds_accepted(grade: int) -> None:
    report = CancerSymptomReportCreate(symptom_name="Fatigue", severity_grade=grade)
    assert report.severity_grade == grade


@pytest.mark.parametrize("grade", [0, 6, -1, 10, 2.5])
def test_severity_grade_out_of_bounds_rejected(grade: float) -> None:
    with pytest.raises(ValidationError):
        CancerSymptomReportCreate.model_validate(
            {"symptom_name": "Fatigue", "severity_grade": grade}
        )


def test_severity_grade_constraint_also_enforced_in_database_schema() -> None:
    table = Base.metadata.tables["cancer.symptom_reports"]
    checks = {str(c.sqltext) for c in table.constraints if hasattr(c, "sqltext")}
    assert "severity_grade >= 1 AND severity_grade <= 5" in checks


def test_client_cannot_claim_verification_status_on_symptom() -> None:
    with pytest.raises(ValidationError):
        CancerSymptomReportCreate.model_validate(
            {"symptom_name": "Nausea", "severity_grade": 2,
             "verification_status": "clinician_verified"}
        )


def test_future_symptom_onset_rejected() -> None:
    with pytest.raises(ValidationError):
        CancerSymptomReportCreate(
            symptom_name="Nausea", severity_grade=2, onset_at=utc_now() + timedelta(days=1)
        )


def test_future_diagnosis_date_rejected() -> None:
    with pytest.raises(ValidationError):
        CancerProfileUpdate(diagnosis_date=utc_now().date() + timedelta(days=2))


# ---------------------------------------------------------------------------------------------
# No automated chemotherapy dosing — anywhere
# ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("dose_field", ["dose_mg", "dose", "dosage", "dose_per_m2", "bsa_dose"])
def test_treatment_plan_rejects_any_dose_field(dose_field: str) -> None:
    with pytest.raises(ValidationError):
        TreatmentPlanCreate.model_validate(
            {"regimen_name": "Synthetic regimen A", "planned_cycles": 4, dose_field: 100}
        )


def test_cancer_schema_has_no_dose_columns() -> None:
    cancer_tables = [t for t in Base.metadata.tables.values() if t.schema == "cancer"]
    assert len(cancer_tables) == 6
    for table in cancer_tables:
        for column in table.columns:
            assert "dose" not in column.name and "dosage" not in column.name, column


def test_treatment_plan_cycle_numbers_validated() -> None:
    with pytest.raises(ValidationError):
        TreatmentPlanCreate(
            regimen_name="Synthetic regimen A",
            planned_cycles=2,
            cycles=[{"cycle_number": 1}, {"cycle_number": 1}],  # type: ignore[list-item]
        )
    with pytest.raises(ValidationError):
        TreatmentPlanCreate(
            regimen_name="Synthetic regimen A",
            planned_cycles=2,
            cycles=[{"cycle_number": 3}],  # type: ignore[list-item]
        )
    with pytest.raises(ValidationError):
        TreatmentPlanCreate(regimen_name="Synthetic regimen A", planned_cycles=0)


# ---------------------------------------------------------------------------------------------
# Session creation invariants
# ---------------------------------------------------------------------------------------------


def test_new_session_completed_requires_actual_at() -> None:
    with pytest.raises(ValidationError):
        TreatmentSessionCreate(cycle_id=new_uuid(), scheduled_at=utc_now(), status=S.COMPLETED)
    ok = TreatmentSessionCreate(
        cycle_id=new_uuid(), scheduled_at=utc_now(), status=S.COMPLETED, actual_at=utc_now()
    )
    assert ok.status == S.COMPLETED


@pytest.mark.parametrize("status", [S.CANCELLED, S.POSTPONED, S.STATUS_UNKNOWN])
def test_new_session_cannot_start_in_non_initial_status(status: S) -> None:
    with pytest.raises(ValidationError):
        TreatmentSessionCreate(cycle_id=new_uuid(), scheduled_at=utc_now(), status=status)


def test_scheduled_session_cannot_have_actual_at() -> None:
    with pytest.raises(ValidationError):
        TreatmentSessionCreate(cycle_id=new_uuid(), scheduled_at=utc_now(), actual_at=utc_now())
