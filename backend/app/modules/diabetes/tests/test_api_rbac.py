"""HTTP tests: RBAC 403 enforcement, audit trail, provenance, validation, and happy paths."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.audit.service import AuditService
from app.modules.diabetes.mocks import MockConditionRegistryService
from app.modules.diabetes.tests.conftest import World
from app.shared.enums import ConditionCaseStatus
from app.shared.errors import ErrorCode
from app.shared.ids import new_uuid
from app.shared.time import utc_now

READ_RESOURCES = ["profile", "glucose-readings", "hba1c", "symptoms", "follow-ups"]


def _profile_body() -> dict[str, Any]:
    return {
        "diabetes_type": "type_2",
        "diagnosis_date": "2024-03-10",
        "target_fasting_min": 80.0,
        "target_fasting_max": 130.0,
        "frequency_instructions": "Check fasting glucose every morning before breakfast.",
    }


def _glucose_body(value: float = 6.1, unit: str = "mmol/L") -> dict[str, Any]:
    return {
        "value": value,
        "unit": unit,
        "context": "fasting",
        "source_device": "Synthetic Glucometer",
    }


def _assert_error(res: Any, status: int, code: ErrorCode) -> None:
    assert res.status_code == status, res.text
    body = res.json()
    assert body["error"]["code"] == code.value
    assert body["error"]["request_id"] == res.headers["X-Request-Id"]


# ---------------------------------------------------------------------------------------------
# Authentication & case resolution
# ---------------------------------------------------------------------------------------------


def test_unauthenticated_request_is_401(client: TestClient, world: World) -> None:
    _assert_error(client.get(world.url("glucose-readings")), 401, ErrorCode.AUTH_TOKEN_MISSING)


def test_unknown_case_and_cancer_case_are_404(client: TestClient, world: World) -> None:
    unknown = client.get(world.url("glucose-readings", new_uuid()), headers=world.patient.headers)
    _assert_error(unknown, 404, ErrorCode.RESOURCE_NOT_FOUND)

    cancer = client.get(
        world.url("glucose-readings", world.cancer_case_id),
        headers=world.patient.headers,
    )
    _assert_error(cancer, 404, ErrorCode.RESOURCE_NOT_FOUND)


# ---------------------------------------------------------------------------------------------
# RBAC 403 tests (assignment §9)
# ---------------------------------------------------------------------------------------------


def test_patient_blocked_from_modifying_clinician_target_ranges_403(
    client: TestClient, world: World, db_session: Session
) -> None:
    res = client.patch(world.url("profile"), headers=world.patient.headers, json=_profile_body())
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)

    # Audit log must record the denied attempt and nothing should be saved.
    events, _ = AuditService(db_session).list_patient_history(world.patient.user_id, limit=100)
    profile_events = [e for e in events if e.action == "diabetes.profile.update"]
    assert [e.outcome for e in profile_events] == ["denied"]
    assert profile_events[0].metadata_json == {"reason": "ACCESS_DENIED_ROLE"}


def test_patient_blocked_from_creating_follow_up_403(client: TestClient, world: World) -> None:
    res = client.post(
        world.url("follow-ups"),
        headers=world.patient.headers,
        json={"due_date": utc_now().date().isoformat(), "outstanding_test": "HbA1c lab"},
    )
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)


@pytest.mark.parametrize("resource", READ_RESOURCES)
def test_pharmacist_blocked_from_diabetes_reads_403(
    client: TestClient, world: World, resource: str
) -> None:
    res = client.get(world.url(resource), headers=world.pharmacist.headers)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_pharmacist_blocked_from_diabetes_writes_403(client: TestClient, world: World) -> None:
    writes = [
        ("PATCH", world.url("profile"), _profile_body()),
        ("POST", world.url("glucose-readings"), _glucose_body()),
        ("POST", world.url("hba1c"), {"value_percent": 7.1, "test_date": "2026-11-15"}),
        ("POST", world.url("symptoms"), {"symptom_name": "Dizziness", "severity_grade": 2}),
        ("POST", world.url("follow-ups"), {"due_date": "2026-12-20", "outstanding_test": "HbA1c"}),
    ]
    for method, url, body in writes:
        res = client.request(method, url, headers=world.pharmacist.headers, json=body)
        assert res.status_code == 403, f"{method} {url}: {res.text}"


def test_caregiver_without_diabetes_scope_blocked_403(
    client: TestClient, world: World
) -> None:
    res_read = client.get(
        world.url("glucose-readings"), headers=world.caregiver_no_diabetes.headers
    )
    _assert_error(res_read, 403, ErrorCode.ACCESS_DENIED_SCOPE)

    res_write = client.post(
        world.url("glucose-readings"),
        headers=world.caregiver_no_diabetes.headers,
        json=_glucose_body(),
    )
    _assert_error(res_write, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_caregiver_view_only_can_read_but_cannot_log_glucose_403(
    client: TestClient, world: World
) -> None:
    read_res = client.get(
        world.url("glucose-readings"), headers=world.caregiver_view_only.headers
    )
    assert read_res.status_code == 200, read_res.text

    write_res = client.post(
        world.url("glucose-readings"),
        headers=world.caregiver_view_only.headers,
        json=_glucose_body(),
    )
    _assert_error(write_res, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_clinician_without_diabetes_scope_blocked_403(
    client: TestClient, world: World
) -> None:
    res = client.get(
        world.url("glucose-readings"), headers=world.gp_without_diabetes_scope.headers
    )
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_other_patient_blocked_403(client: TestClient, world: World) -> None:
    res = client.get(world.url("glucose-readings"), headers=world.other_patient.headers)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_RELATIONSHIP)


# ---------------------------------------------------------------------------------------------
# Happy paths, provenance, validation, and closed case protection
# ---------------------------------------------------------------------------------------------


def test_clinician_and_patient_end_to_end_flow_and_provenance(
    client: TestClient, world: World
) -> None:
    # 1. Clinician authors diabetes profile, target range, and monitoring plan.
    prof_res = client.patch(
        world.url("profile"),
        headers=world.endo.headers,
        json=_profile_body(),
    )
    assert prof_res.status_code == 200, prof_res.text
    prof = prof_res.json()
    assert prof["diabetes_type"] == "type_2"
    assert prof["target_fasting_min"] == 80.0
    assert prof["target_fasting_max"] == 130.0
    assert prof["verification_status"] == "clinician_verified"
    assert prof["monitoring_plan"]["frequency_instructions"].startswith("Check fasting")

    # 2. Patient logs a reading in mmol/L -> converted to mg/dL, kept self_reported.
    read_res = client.post(
        world.url("glucose-readings"),
        headers=world.patient.headers,
        json=_glucose_body(value=6.0, unit="mmol/L"),
    )
    assert read_res.status_code == 201, read_res.text
    reading = read_res.json()
    assert reading["original_value"] == 6.0
    assert reading["original_unit"] == "mmol/L"
    assert reading["value_mg_dl"] == pytest.approx(108.11, abs=0.05)
    assert reading["verification_status"] == "self_reported"

    # 3. Delegated caregiver logs a reading -> self_reported.
    cg_res = client.post(
        world.url("glucose-readings"),
        headers=world.caregiver_glucose.headers,
        json=_glucose_body(value=145.0, unit="mg/dL"),
    )
    assert cg_res.status_code == 201, cg_res.text
    assert cg_res.json()["verification_status"] == "self_reported"

    # 4. List returns paginated readings + computed 14-day trend stats.
    list_res = client.get(
        world.url("glucose-readings?days=14"),
        headers=world.endo.headers,
    )
    assert list_res.status_code == 200, list_res.text
    listed = list_res.json()
    assert listed["total"] == 2
    assert listed["trends"]["reading_count"] == 2
    assert listed["trends"]["in_range_count"] == 1
    assert listed["trends"]["above_range_count"] == 1

    # 5. Clinician logs HbA1c and follow-up.
    hba1c_res = client.post(
        world.url("hba1c"),
        headers=world.endo.headers,
        json={"value_percent": 7.2, "test_date": "2026-11-10"},
    )
    assert hba1c_res.status_code == 201, hba1c_res.text
    assert hba1c_res.json()["verification_status"] == "clinician_verified"

    fu_res = client.post(
        world.url("follow-ups"),
        headers=world.endo.headers,
        json={"due_date": "2026-12-28", "outstanding_test": "Quarterly HbA1c"},
    )
    assert fu_res.status_code == 201, fu_res.text


def test_negative_glucose_and_closed_case_rejected_400_or_422(
    client: TestClient, world: World, registry: MockConditionRegistryService
) -> None:
    bad_glucose = client.post(
        world.url("glucose-readings"),
        headers=world.patient.headers,
        json=_glucose_body(value=-10.0, unit="mg/dL"),
    )
    assert bad_glucose.status_code in (400, 422)

    registry.set_status(world.case_id, ConditionCaseStatus.CLOSED)
    closed_res = client.post(
        world.url("glucose-readings"),
        headers=world.patient.headers,
        json=_glucose_body(value=105.0, unit="mg/dL"),
    )
    _assert_error(closed_res, 400, ErrorCode.INVALID_STATE_TRANSITION)
