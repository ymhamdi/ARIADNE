"""HTTP tests: RBAC 403s, audit trail, provenance, validation and happy-path flows."""

from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.audit.service import AuditService
from app.modules.cancer.mocks import MockConditionRegistryService
from app.modules.cancer.tests.conftest import Actor, World
from app.shared.enums import ConditionCaseStatus
from app.shared.errors import ErrorCode
from app.shared.ids import new_uuid
from app.shared.time import utc_now

READ_RESOURCES = ["profile", "treatment-plans", "treatment-sessions", "symptoms", "follow-ups"]


def _soon(hours: int = 48) -> str:
    return (utc_now() + timedelta(hours=hours)).isoformat()


def _plan_body() -> dict[str, Any]:
    return {
        "regimen_name": "Synthetic regimen A",
        "protocol_ref": "SYN-PROTOCOL-001",
        "planned_cycles": 4,
        "start_date": utc_now().date().isoformat(),
        "cycles": [{"cycle_number": 1}, {"cycle_number": 2}],
    }


def _symptom_body(grade: int = 2) -> dict[str, Any]:
    return {"symptom_name": "Fatigue", "severity_grade": grade, "patient_note": "Synthetic note"}


def _create_plan(client: TestClient, world: World) -> dict[str, Any]:
    res = client.post(world.url("treatment-plans"), headers=world.oncologist.headers,
                      json=_plan_body())
    assert res.status_code == 201, res.text
    body: dict[str, Any] = res.json()
    return body


def _clinician_only_writes(world: World, cycle_id: str) -> list[tuple[str, str, dict[str, Any]]]:
    return [
        ("PATCH", world.url("profile"), {"diagnosis_label": "Synthetic diagnosis"}),
        ("POST", world.url("treatment-plans"), _plan_body()),
        ("POST", world.url("treatment-sessions"), {"cycle_id": cycle_id, "scheduled_at": _soon()}),
        ("POST", world.url("follow-ups"), {"due_date": utc_now().date().isoformat()}),
    ]


def _assert_error(res: Any, status: int, code: ErrorCode) -> None:
    assert res.status_code == status, res.text
    body = res.json()
    assert body["error"]["code"] == code.value
    assert body["error"]["request_id"] == res.headers["X-Request-Id"]


# ---------------------------------------------------------------------------------------------
# Authentication & case resolution
# ---------------------------------------------------------------------------------------------


def test_unauthenticated_request_is_401(client: TestClient, world: World) -> None:
    _assert_error(client.get(world.url("symptoms")), 401, ErrorCode.AUTH_TOKEN_MISSING)


def test_unknown_case_and_non_cancer_case_are_404(client: TestClient, world: World) -> None:
    unknown = client.get(world.url("symptoms", new_uuid()), headers=world.patient.headers)
    _assert_error(unknown, 404, ErrorCode.RESOURCE_NOT_FOUND)
    diabetes = client.get(
        world.url("symptoms", world.diabetes_case_id), headers=world.patient.headers
    )
    _assert_error(diabetes, 404, ErrorCode.RESOURCE_NOT_FOUND)


# ---------------------------------------------------------------------------------------------
# Required RBAC 403 tests (assignment §9)
# ---------------------------------------------------------------------------------------------


def test_patient_blocked_from_altering_treatment_plan_403(
    client: TestClient, world: World, db_session: Session
) -> None:
    res = client.post(world.url("treatment-plans"), headers=world.patient.headers,
                      json=_plan_body())
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)

    # Nothing persisted, and the denial is in the append-only audit trail (not logged "allowed").
    listed = client.get(world.url("treatment-plans"), headers=world.patient.headers)
    assert listed.json()["total"] == 0
    events, _ = AuditService(db_session).list_patient_history(world.patient.user_id, limit=100)
    plan_events = [e for e in events if e.action == "cancer.treatment_plan.create"]
    assert [e.outcome for e in plan_events] == ["denied"]
    assert plan_events[0].metadata_json == {"reason": "ACCESS_DENIED_ROLE"}


def test_patient_blocked_from_every_clinician_only_write_403(
    client: TestClient, world: World
) -> None:
    cycle_id = _create_plan(client, world)["cycles"][0]["id"]
    for method, url, body in _clinician_only_writes(world, cycle_id):
        res = client.request(method, url, headers=world.patient.headers, json=body)
        _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)


@pytest.mark.parametrize("resource", READ_RESOURCES)
def test_pharmacist_blocked_from_oncology_reads_403(
    client: TestClient, world: World, resource: str
) -> None:
    res = client.get(world.url(resource), headers=world.pharmacist.headers)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_pharmacist_blocked_from_oncology_writes_403(client: TestClient, world: World) -> None:
    cycle_id = _create_plan(client, world)["cycles"][0]["id"]
    for method, url, body in _clinician_only_writes(world, cycle_id):
        res = client.request(method, url, headers=world.pharmacist.headers, json=body)
        _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)
    symptom = client.post(world.url("symptoms"), headers=world.pharmacist.headers,
                          json=_symptom_body())
    _assert_error(symptom, 403, ErrorCode.ACCESS_DENIED_ROLE)


@pytest.mark.parametrize("resource", READ_RESOURCES)
def test_caregiver_without_cancer_scope_blocked_403(
    client: TestClient, world: World, resource: str
) -> None:
    res = client.get(world.url(resource), headers=world.caregiver_no_cancer.headers)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_caregiver_without_cancer_scope_cannot_log_symptom_403(
    client: TestClient, world: World
) -> None:
    res = client.post(world.url("symptoms"), headers=world.caregiver_no_cancer.headers,
                      json=_symptom_body())
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_SCOPE)


# ---------------------------------------------------------------------------------------------
# Additional least-privilege checks
# ---------------------------------------------------------------------------------------------


def test_caregiver_view_only_reads_but_cannot_log_symptom(client: TestClient, world: World) -> None:
    assert client.get(world.url("symptoms"),
                      headers=world.caregiver_view_only.headers).status_code == 200
    res = client.post(world.url("symptoms"), headers=world.caregiver_view_only.headers,
                      json=_symptom_body())
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_caregiver_cannot_author_clinical_records_even_with_cancer_scope(
    client: TestClient, world: World
) -> None:
    cycle_id = _create_plan(client, world)["cycles"][0]["id"]
    for method, url, body in _clinician_only_writes(world, cycle_id):
        res = client.request(method, url, headers=world.caregiver_symptoms.headers, json=body)
        _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)


def test_clinician_without_cancer_care_scope_blocked_403(client: TestClient, world: World) -> None:
    gp = world.gp_without_cancer_scope
    _assert_error(client.get(world.url("symptoms"), headers=gp.headers),
                  403, ErrorCode.ACCESS_DENIED_SCOPE)
    _assert_error(client.post(world.url("treatment-plans"), headers=gp.headers,
                              json=_plan_body()),
                  403, ErrorCode.ACCESS_DENIED_SCOPE)


def test_clinic_staff_blocked_from_oncology_records_403(client: TestClient, world: World) -> None:
    res = client.get(world.url("symptoms"), headers=world.clinic_staff.headers)
    assert res.status_code == 403
    assert res.json()["error"]["code"] in {
        ErrorCode.ACCESS_DENIED_RELATIONSHIP.value,
        ErrorCode.ACCESS_DENIED_SCOPE.value,
    }


def test_patient_cannot_read_another_patients_cancer_case_403(
    client: TestClient, world: World
) -> None:
    res = client.get(world.url("symptoms", world.other_patient_case_id),
                     headers=world.patient.headers)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_RELATIONSHIP)


def test_revoked_caregiver_grant_blocks_next_request(client: TestClient, world: World) -> None:
    cg = world.caregiver_symptoms
    assert client.get(world.url("symptoms"), headers=cg.headers).status_code == 200
    revoke = client.delete(
        f"/api/v1/patients/{world.patient.user_id}/access-grants/{world.grant_ids['symptoms']}",
        headers=world.patient.headers,
    )
    assert revoke.status_code == 200
    _assert_error(client.get(world.url("symptoms"), headers=cg.headers),
                  403, ErrorCode.CONSENT_REVOKED_OR_EXPIRED)


def _actor_reads(client: TestClient, world: World, actor: Actor) -> None:
    for resource in READ_RESOURCES[1:]:
        assert client.get(world.url(resource), headers=actor.headers).status_code == 200


def test_authorized_readers_can_read_all_collections(client: TestClient, world: World) -> None:
    for actor in (world.patient, world.oncologist, world.caregiver_view_only):
        _actor_reads(client, world, actor)


def test_reads_are_audited_as_allowed(
    client: TestClient, world: World, db_session: Session
) -> None:
    client.get(world.url("symptoms"), headers=world.patient.headers)
    events, _ = AuditService(db_session).list_patient_history(world.patient.user_id, limit=100)
    reads = [e for e in events if e.resource_type == "cancer_symptom_report"]
    assert len(reads) == 1
    assert reads[0].action == "view_cancer"
    assert reads[0].outcome == "allowed"


# ---------------------------------------------------------------------------------------------
# Provenance, validation and clinician journey
# ---------------------------------------------------------------------------------------------


def test_patient_symptom_is_forced_self_reported(client: TestClient, world: World) -> None:
    res = client.post(world.url("symptoms"), headers=world.patient.headers, json=_symptom_body(3))
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["verification_status"] == "self_reported"
    assert body["recorded_by_role"] == "patient"
    assert body["severity_grade"] == 3

    spoof = client.post(
        world.url("symptoms"),
        headers=world.patient.headers,
        json={**_symptom_body(), "verification_status": "clinician_verified"},
    )
    _assert_error(spoof, 422, ErrorCode.SCHEMA_CONSTRAINT_FAILED)


def test_caregiver_and_clinician_symptom_provenance(client: TestClient, world: World) -> None:
    cg = client.post(world.url("symptoms"), headers=world.caregiver_symptoms.headers,
                     json=_symptom_body())
    assert cg.status_code == 201, cg.text
    assert cg.json()["verification_status"] == "self_reported"
    assert cg.json()["recorded_by_role"] == "caregiver"

    doc = client.post(world.url("symptoms"), headers=world.oncologist.headers,
                      json=_symptom_body())
    assert doc.status_code == 201
    assert doc.json()["verification_status"] == "clinician_verified"


@pytest.mark.parametrize("grade", [0, 6])
def test_symptom_severity_out_of_range_is_422(client: TestClient, world: World, grade: int) -> None:
    res = client.post(world.url("symptoms"), headers=world.patient.headers,
                      json=_symptom_body(grade))
    _assert_error(res, 422, ErrorCode.SCHEMA_CONSTRAINT_FAILED)


def test_treatment_plan_with_dose_field_is_422(client: TestClient, world: World) -> None:
    res = client.post(world.url("treatment-plans"), headers=world.oncologist.headers,
                      json={**_plan_body(), "dose_mg": 120})
    _assert_error(res, 422, ErrorCode.SCHEMA_CONSTRAINT_FAILED)


def test_clinician_journey_profile_plan_session_follow_up(client: TestClient, world: World) -> None:
    onco = world.oncologist
    missing = client.get(world.url("profile"), headers=onco.headers)
    _assert_error(missing, 404, ErrorCode.RESOURCE_NOT_FOUND)
    assert missing.json()["error"]["details"] == {"reason": "profile_not_recorded"}

    no_label = client.patch(world.url("profile"), headers=onco.headers,
                            json={"stage_summary": "Stage II (synthetic)"})
    _assert_error(no_label, 400, ErrorCode.VALIDATION_ERROR)

    created = client.patch(
        world.url("profile"),
        headers=onco.headers,
        json={"diagnosis_label": "Synthetic breast carcinoma", "stage_summary": "Stage II"},
    )
    assert created.status_code == 200, created.text
    assert created.json()["verification_status"] == "clinician_verified"
    updated = client.patch(world.url("profile"), headers=onco.headers,
                           json={"oncology_team_summary": "Synthetic oncology team"})
    assert updated.json()["diagnosis_label"] == "Synthetic breast carcinoma"
    assert updated.json()["oncology_team_summary"] == "Synthetic oncology team"
    assert client.get(world.url("profile"),
                      headers=world.patient.headers).json()["stage_summary"] == "Stage II"

    plan = _create_plan(client, world)
    assert plan["approved_by_clinician_id"] == str(onco.user_id)
    assert plan["verification_status"] == "clinician_verified"
    assert [c["cycle_number"] for c in plan["cycles"]] == [1, 2]
    assert {c["status"] for c in plan["cycles"]} == {"planned"}

    session = client.post(
        world.url("treatment-sessions"),
        headers=onco.headers,
        json={"cycle_id": plan["cycles"][0]["id"], "scheduled_at": _soon()},
    )
    assert session.status_code == 201, session.text
    assert session.json()["status"] == "scheduled"
    assert session.json()["facility_org_id"] == str(world.clinic_id)
    assert session.json()["scheduled_at"].endswith("Z") or "+00:00" in session.json()[
        "scheduled_at"]

    foreign_cycle = client.post(
        world.url("treatment-sessions"),
        headers=onco.headers,
        json={"cycle_id": str(new_uuid()), "scheduled_at": _soon()},
    )
    _assert_error(foreign_cycle, 404, ErrorCode.RESOURCE_NOT_FOUND)

    follow_up = client.post(
        world.url("follow-ups"),
        headers=onco.headers,
        json={"due_date": (utc_now() + timedelta(days=21)).date().isoformat(),
              "requested_tests": ["CBC (synthetic)", "Imaging review"]},
    )
    assert follow_up.status_code == 201, follow_up.text
    assert follow_up.json()["pending_result"] is True
    assert follow_up.json()["owner_user_id"] == str(onco.user_id)

    for resource, expected in (("treatment-plans", 1), ("treatment-sessions", 1),
                               ("follow-ups", 1)):
        assert client.get(world.url(resource),
                          headers=world.patient.headers).json()["total"] == expected


def test_only_one_active_cancer_profile_per_patient_409(
    client: TestClient, world: World, registry: MockConditionRegistryService
) -> None:
    second = registry.register_case(patient_id=world.patient.user_id)
    body = {"diagnosis_label": "Synthetic diagnosis"}
    assert client.patch(world.url("profile"), headers=world.oncologist.headers,
                        json=body).status_code == 200
    dup = client.patch(world.url("profile", second.id), headers=world.oncologist.headers,
                       json=body)
    _assert_error(dup, 409, ErrorCode.DUPLICATE_RESOURCE)

    registry.set_status(world.case_id, ConditionCaseStatus.CLOSED)
    assert client.patch(world.url("profile", second.id), headers=world.oncologist.headers,
                        json=body).status_code == 200


def test_closed_case_rejects_new_records_but_stays_readable(
    client: TestClient, world: World, registry: MockConditionRegistryService
) -> None:
    registry.set_status(world.case_id, ConditionCaseStatus.CLOSED)
    res = client.post(world.url("symptoms"), headers=world.patient.headers, json=_symptom_body())
    _assert_error(res, 400, ErrorCode.INVALID_STATE_TRANSITION)
    assert client.get(world.url("symptoms"), headers=world.patient.headers).status_code == 200


def test_pagination_envelope(client: TestClient, world: World) -> None:
    for grade in (1, 2, 3):
        client.post(world.url("symptoms"), headers=world.patient.headers,
                    json=_symptom_body(grade))
    page1 = client.get(world.url("symptoms") + "?limit=2", headers=world.patient.headers).json()
    assert (len(page1["items"]), page1["total"], page1["has_more"]) == (2, 3, True)
    page2 = client.get(world.url("symptoms") + "?limit=2&offset=2",
                       headers=world.patient.headers).json()
    assert (len(page2["items"]), page2["has_more"]) == (1, False)
    too_big = client.get(world.url("symptoms") + "?limit=101", headers=world.patient.headers)
    _assert_error(too_big, 422, ErrorCode.SCHEMA_CONSTRAINT_FAILED)
