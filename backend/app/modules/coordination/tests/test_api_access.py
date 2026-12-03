"""HTTP tests: RBAC 403s (assignment §9), audit trail, validation and happy-path flows."""

from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.events.schemas import DomainEvent
from app.modules.audit.service import AuditService
from app.modules.coordination.mocks import MockPatientCoreService
from app.modules.coordination.models import CareTask
from app.modules.coordination.tests.conftest import World
from app.shared.errors import ErrorCode
from app.shared.ids import new_uuid
from app.shared.time import utc_now


def _in(hours: float) -> str:
    return (utc_now() + timedelta(hours=hours)).isoformat()


def _task_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "title": "Repeat HbA1c in 3 months",
        "task_type": "lab_test",
        "due_at": _in(72),
    }
    body.update(overrides)
    return body


def _appointment_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "start_at": _in(48),
        "channel": "in_person",
        "location": "Synthetic Clinic Beja, room 2",
        "reason": "Follow-up visit",
    }
    body.update(overrides)
    return body


def _assert_error(res: Any, status: int, code: ErrorCode) -> None:
    assert res.status_code == status, res.text
    body = res.json()
    assert body["error"]["code"] == code.value
    assert body["error"]["request_id"] == res.headers["X-Request-Id"]


def _create_task(client: TestClient, world: World, **overrides: Any) -> dict[str, Any]:
    res = client.post(world.url("care-tasks"), headers=world.doctor.headers,
                      json=_task_body(**overrides))
    assert res.status_code == 201, res.text
    body: dict[str, Any] = res.json()
    return body


def _audit_rows(db: Session, patient_id: UUID) -> list[Any]:
    rows, _ = AuditService(db).list_patient_history(patient_id, limit=100)
    return rows


# ---------------------------------------------------------------------------------------------
# Authentication & existence
# ---------------------------------------------------------------------------------------------


def test_unauthenticated_request_is_401(client: TestClient, world: World) -> None:
    _assert_error(client.get(world.url("care-tasks")), 401, ErrorCode.AUTH_TOKEN_MISSING)


def test_unknown_patient_is_404_for_authorized_actor(
    client: TestClient, world: World, patient_core: MockPatientCoreService
) -> None:
    patient_core.mark_unknown(world.pid)
    # The care-team doctor passes the relationship gate, then the record is missing -> 404.
    res = client.get(world.url("care-tasks"), headers=world.doctor.headers)
    _assert_error(res, 404, ErrorCode.RESOURCE_NOT_FOUND)
    # A "patient" with no owned record has no relationship at all -> 403, never a 404 probe.
    own = client.get(world.url("care-tasks"), headers=world.patient.headers)
    _assert_error(own, 403, ErrorCode.ACCESS_DENIED_RELATIONSHIP)


def test_patching_unknown_task_is_404(client: TestClient, world: World) -> None:
    res = client.patch(f"/api/v1/care-tasks/{new_uuid()}", headers=world.doctor.headers,
                       json={"status": "completed"})
    _assert_error(res, 404, ErrorCode.RESOURCE_NOT_FOUND)


# ---------------------------------------------------------------------------------------------
# Required RBAC 403 tests
# ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("resource", ["care-plans", "care-tasks", "appointments", "referrals"])
def test_pharmacist_is_refused_every_coordination_read(
    client: TestClient, world: World, resource: str
) -> None:
    res = client.get(world.url(resource), headers=world.pharmacist.headers)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_SCOPE)


@pytest.mark.parametrize(
    ("resource", "body"),
    [
        ("care-plans", {"title": "Plan", "goal_summary": "Goal"}),
        ("care-tasks", _task_body()),
        ("appointments", _appointment_body()),
        ("referrals", {"target_specialty": "cardiology", "reason": "Synthetic reason"}),
    ],
)
def test_pharmacist_is_refused_every_coordination_write(
    client: TestClient, world: World, db_session: Session, resource: str, body: dict[str, Any]
) -> None:
    res = client.post(world.url(resource), headers=world.pharmacist.headers, json=body)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)
    denied = [r for r in _audit_rows(db_session, world.pid) if r.outcome == "denied"]
    assert denied and denied[0].actor_user_id == world.pharmacist.user_id


def test_caregiver_without_care_tasks_grant_is_403(client: TestClient, world: World) -> None:
    no_grant = client.get(world.url("care-tasks"), headers=world.caregiver_none.headers)
    _assert_error(no_grant, 403, ErrorCode.ACCESS_DENIED_RELATIONSHIP)
    # Holds a grant, but for appointments only.
    wrong_scope = client.get(world.url("care-tasks"),
                             headers=world.caregiver_appointments.headers)
    _assert_error(wrong_scope, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_unassigned_doctor_is_403_relationship(
    client: TestClient, world: World, db_session: Session
) -> None:
    res = client.post(world.url("care-tasks"), headers=world.doctor_other_clinic.headers,
                      json=_task_body())
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_RELATIONSHIP)
    reads = client.get(world.url("care-tasks"), headers=world.doctor_other_clinic.headers)
    _assert_error(reads, 403, ErrorCode.ACCESS_DENIED_RELATIONSHIP)


def test_doctor_without_care_tasks_scope_is_403_scope(client: TestClient, world: World) -> None:
    res = client.post(world.url("care-tasks"), headers=world.doctor_profile_only.headers,
                      json=_task_body())
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_patient_cannot_author_clinical_coordination_items(
    client: TestClient, world: World
) -> None:
    for resource, body in (
        ("care-plans", {"title": "Plan", "goal_summary": "Goal"}),
        ("care-tasks", _task_body()),
        ("referrals", {"target_specialty": "cardiology", "reason": "Synthetic"}),
        ("appointments", _appointment_body()),
    ):
        res = client.post(world.url(resource), headers=world.patient.headers, json=body)
        _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)


def test_clinic_staff_manages_appointments_only(client: TestClient, world: World) -> None:
    created = client.post(world.url("appointments"), headers=world.clinic_staff.headers,
                          json=_appointment_body(clinician_user_id=str(world.doctor.user_id)))
    assert created.status_code == 201, created.text
    assert created.json()["created_by_role"] == "clinic_staff"
    assert created.json()["clinician_user_id"] == str(world.doctor.user_id)

    listed = client.get(world.url("appointments"), headers=world.clinic_staff.headers)
    assert listed.status_code == 200 and listed.json()["total"] == 1

    task = client.post(world.url("care-tasks"), headers=world.clinic_staff.headers,
                       json=_task_body())
    _assert_error(task, 403, ErrorCode.ACCESS_DENIED_ROLE)
    tasks = client.get(world.url("care-tasks"), headers=world.clinic_staff.headers)
    _assert_error(tasks, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_other_patient_cannot_read_or_update(client: TestClient, world: World) -> None:
    task = _create_task(client, world)
    reads = client.get(world.url("care-tasks"), headers=world.other_patient.headers)
    _assert_error(reads, 403, ErrorCode.ACCESS_DENIED_RELATIONSHIP)
    patch = client.patch(f"/api/v1/care-tasks/{task['id']}",
                         headers=world.other_patient.headers, json={"status": "completed"})
    _assert_error(patch, 403, ErrorCode.ACCESS_DENIED_RELATIONSHIP)


# ---------------------------------------------------------------------------------------------
# Task status updates by role
# ---------------------------------------------------------------------------------------------


def test_patient_reports_progress_but_cannot_cancel(client: TestClient, world: World) -> None:
    task = _create_task(client, world)
    url = f"/api/v1/care-tasks/{task['id']}"

    cancel = client.patch(url, headers=world.patient.headers, json={"status": "cancelled"})
    _assert_error(cancel, 403, ErrorCode.ACCESS_DENIED_SCOPE)
    reschedule = client.patch(url, headers=world.patient.headers, json={"due_at": _in(200)})
    _assert_error(reschedule, 403, ErrorCode.ACCESS_DENIED_SCOPE)
    unknown = client.patch(url, headers=world.patient.headers, json={"status": "status_unknown"})
    _assert_error(unknown, 403, ErrorCode.ACCESS_DENIED_SCOPE)

    done = client.patch(url, headers=world.patient.headers,
                        json={"status": "completed", "status_note": "Blood test done"})
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["status"] == "completed"
    assert body["completed_at"] is not None
    assert body["status_changed_by_user_id"] == str(world.patient.user_id)

    again = client.patch(url, headers=world.doctor.headers, json={"status": "pending"})
    _assert_error(again, 400, ErrorCode.INVALID_STATE_TRANSITION)


def test_caregiver_needs_manage_care_tasks_to_update(client: TestClient, world: World) -> None:
    task = _create_task(client, world)
    url = f"/api/v1/care-tasks/{task['id']}"

    listed = client.get(world.url("care-tasks"), headers=world.caregiver_view.headers)
    assert listed.status_code == 200 and listed.json()["total"] == 1

    view_only = client.patch(url, headers=world.caregiver_view.headers,
                             json={"status": "completed"})
    _assert_error(view_only, 403, ErrorCode.ACCESS_DENIED_SCOPE)

    managed = client.patch(url, headers=world.caregiver_manage.headers,
                           json={"status": "in_progress"})
    assert managed.status_code == 200, managed.text
    assert managed.json()["status"] == "in_progress"


def test_pharmacist_cannot_update_task(client: TestClient, world: World) -> None:
    task = _create_task(client, world)
    res = client.patch(f"/api/v1/care-tasks/{task['id']}", headers=world.pharmacist.headers,
                       json={"status": "completed"})
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)


def test_overdue_task_surfaces_as_status_unknown_never_noncompliant(
    client: TestClient, world: World, db_session: Session
) -> None:
    task = _create_task(client, world)
    row = db_session.get(CareTask, UUID(task["id"]))
    assert row is not None
    row.due_at = utc_now() - timedelta(days=2)
    db_session.commit()

    listed = client.get(world.url("care-tasks"), headers=world.patient.headers)
    assert listed.status_code == 200
    item = listed.json()["items"][0]
    assert item["status"] == "status_unknown"
    assert "unknown" in item["status_note"].lower()
    assert "compli" not in item["status_note"].lower()
    assert item["status_changed_by_user_id"] is None

    # Re-opening without a new date is refused; re-scheduling re-opens it.
    url = f"/api/v1/care-tasks/{task['id']}"
    stale = client.patch(url, headers=world.doctor.headers, json={"status": "pending"})
    _assert_error(stale, 400, ErrorCode.VALIDATION_ERROR)
    reopened = client.patch(url, headers=world.doctor.headers, json={"due_at": _in(96)})
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["status"] == "pending"
    assert reopened.json()["status_note"] is None


# ---------------------------------------------------------------------------------------------
# Happy paths, events and audit
# ---------------------------------------------------------------------------------------------


def test_doctor_creates_plan_and_linked_task(
    client: TestClient, world: World, db_session: Session, captured_events: list[DomainEvent]
) -> None:
    case_id = str(new_uuid())
    plan = client.post(
        world.url("care-plans"),
        headers=world.doctor.headers,
        json={
            "title": "Post-discharge follow-up",
            "goal_summary": "Keep the follow-up visits and tests on track",
            "condition_case_id": case_id,
        },
    )
    assert plan.status_code == 201, plan.text
    plan_body = plan.json()
    assert plan_body["status"] == "active"
    assert plan_body["created_by_role"] == "clinician"
    assert plan_body["organization_id"] == str(world.clinic_id)

    task = _create_task(client, world, care_plan_id=plan_body["id"],
                        assigned_to_user_id=str(world.pid))
    assert task["care_plan_id"] == plan_body["id"]
    assert task["condition_case_id"] == case_id  # inherited from the plan
    assert task["status"] == "pending"
    assert task["source_module"] == "manual"
    assert task["due_at"].endswith(("Z", "+00:00"))

    assert [e.event_name for e in captured_events] == ["CareTaskCreated"]
    event = captured_events[0]
    assert event.patient_id == world.pid
    assert event.payload["care_task_id"] == task["id"]
    assert event.payload["care_plan_id"] == plan_body["id"]

    plans = client.get(world.url("care-plans"), headers=world.caregiver_view.headers)
    assert plans.status_code == 200 and plans.json()["total"] == 1

    allowed = [r for r in _audit_rows(db_session, world.pid)
               if r.action == "care_task.create" and r.outcome == "allowed"]
    assert allowed and allowed[0].actor_user_id == world.doctor.user_id


def test_task_for_foreign_plan_is_404(client: TestClient, world: World) -> None:
    res = client.post(world.url("care-tasks"), headers=world.doctor.headers,
                      json=_task_body(care_plan_id=str(new_uuid())))
    _assert_error(res, 404, ErrorCode.RESOURCE_NOT_FOUND)


def test_referral_with_follow_up_creates_linked_task(
    client: TestClient, world: World, captured_events: list[DomainEvent]
) -> None:
    res = client.post(
        world.url("referrals"),
        headers=world.doctor.headers,
        json={
            "target_specialty": "endocrinology",
            "reason": "Synthetic: specialist review requested",
            "follow_up_due_at": _in(24 * 21),
        },
    )
    assert res.status_code == 201, res.text
    referral = res.json()
    assert referral["status"] == "requested"
    assert referral["referring_clinician_id"] == str(world.doctor.user_id)
    assert referral["follow_up_task_id"] is not None

    tasks = client.get(world.url("care-tasks"), headers=world.patient.headers).json()["items"]
    assert tasks[0]["id"] == referral["follow_up_task_id"]
    assert tasks[0]["task_type"] == "referral_follow_up"
    assert tasks[0]["source_id"] == referral["id"]
    assert len(captured_events) == 1


def test_caregiver_with_appointments_grant_sees_upcoming_only(
    client: TestClient, world: World
) -> None:
    client.post(world.url("appointments"), headers=world.doctor.headers,
                json=_appointment_body(channel="telehealth", location=None))
    res = client.get(world.url("appointments"), headers=world.caregiver_appointments.headers,
                     params={"upcoming": "true"})
    assert res.status_code == 200, res.text
    items = res.json()["items"]
    assert len(items) == 1
    assert items[0]["channel"] == "telehealth"
    assert items[0]["clinician_user_id"] == str(world.doctor.user_id)


def test_list_is_paginated_and_filterable(client: TestClient, world: World) -> None:
    for hours in (30, 10, 20):
        _create_task(client, world, title=f"Task due in {hours}h", due_at=_in(hours))
    _create_task(client, world, title="Undated task", due_at=None)

    page = client.get(world.url("care-tasks"), headers=world.patient.headers,
                      params={"limit": 2})
    body = page.json()
    assert body["total"] == 4 and body["has_more"] is True
    assert [t["title"] for t in body["items"]] == ["Task due in 10h", "Task due in 20h"]

    rest = client.get(world.url("care-tasks"), headers=world.patient.headers,
                      params={"limit": 2, "offset": 2}).json()
    assert [t["title"] for t in rest["items"]] == ["Task due in 30h", "Undated task"]

    pending = client.get(world.url("care-tasks"), headers=world.patient.headers,
                         params={"status": "completed"}).json()
    assert pending["total"] == 0


# ---------------------------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------------------------


def test_past_due_date_is_rejected(client: TestClient, world: World) -> None:
    res = client.post(world.url("care-tasks"), headers=world.doctor.headers,
                      json=_task_body(due_at=_in(-1)))
    _assert_error(res, 400, ErrorCode.VALIDATION_ERROR)


def test_naive_datetime_is_rejected(client: TestClient, world: World) -> None:
    naive = (utc_now() + timedelta(days=2)).replace(tzinfo=None).isoformat()
    res = client.post(world.url("care-tasks"), headers=world.doctor.headers,
                      json=_task_body(due_at=naive))
    _assert_error(res, 422, ErrorCode.SCHEMA_CONSTRAINT_FAILED)


def test_in_person_appointment_needs_location(client: TestClient, world: World) -> None:
    res = client.post(world.url("appointments"), headers=world.doctor.headers,
                      json=_appointment_body(location=None))
    _assert_error(res, 422, ErrorCode.SCHEMA_CONSTRAINT_FAILED)


def test_empty_patch_is_rejected(client: TestClient, world: World) -> None:
    task = _create_task(client, world)
    res = client.patch(f"/api/v1/care-tasks/{task['id']}", headers=world.doctor.headers,
                       json={})
    _assert_error(res, 422, ErrorCode.SCHEMA_CONSTRAINT_FAILED)
