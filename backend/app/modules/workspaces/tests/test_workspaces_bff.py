"""BFF tests: least privilege per section, RBAC 403s (assignment §9), audit, mock labelling."""

from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.audit.service import AuditService
from app.modules.coordination.enums import AppointmentChannel
from app.modules.coordination.schemas import AppointmentCreate, CareTaskCreate
from app.modules.coordination.service import CoordinationService
from app.modules.organizations.schemas import CareTeamAssignmentCreate
from app.modules.organizations.service import OrganizationService
from app.modules.workspaces.tests.conftest import World
from app.shared.enums import DataCategory
from app.shared.errors import ErrorCode
from app.shared.ids import new_uuid
from app.shared.time import utc_now

ROSTER = "/api/v1/workspaces/doctor/patients"
HISTORY = "/api/v1/workspaces/pharmacy/dispense-history"


def _assert_error(res: Any, status: int, code: ErrorCode) -> None:
    assert res.status_code == status, res.text
    assert res.json()["error"]["code"] == code.value


def _audit(db: Session, patient_id: UUID) -> list[Any]:
    rows, _ = AuditService(db).list_patient_history(patient_id, limit=200)
    return rows


def _seed_coordination(coordination: CoordinationService, world: World, db: Session) -> None:
    doctor = world.gp.context()
    coordination.create_care_task(
        world.pid,
        CareTaskCreate(title="Synthetic HbA1c in 3 months",
                       due_at=utc_now() + timedelta(days=90)),
        actor=doctor,
    )
    coordination.create_care_task(
        world.pid,
        CareTaskCreate(title="Synthetic eye exam", due_at=utc_now() + timedelta(hours=1)),
        actor=doctor,
    )
    # Through the public interface only (no coordination.models import, boundary rule 1):
    # evaluate with a clock 2 h ahead so the eye exam becomes `status_unknown`.
    flagged = coordination.detect_overdue_tasks(world.pid, now=utc_now() + timedelta(hours=2))
    assert [t.title for t in flagged] == ["Synthetic eye exam"]
    coordination.create_appointment(
        world.pid,
        AppointmentCreate(
            start_at=utc_now() + timedelta(days=4),
            channel=AppointmentChannel.TELEHEALTH,
        ),
        actor=doctor,
    )


# ---------------------------------------------------------------------------------------------
# Doctor brief — least privilege
# ---------------------------------------------------------------------------------------------


def test_assigned_gp_gets_brief_within_scope_only(
    client: TestClient, world: World, coordination: CoordinationService, db_session: Session
) -> None:
    _seed_coordination(coordination, world, db_session)
    res = client.get(world.brief_url(), headers=world.gp.headers)
    assert res.status_code == 200, res.text
    brief = res.json()

    assert brief["profile"]["display_name"] == "Salma Synthetic"
    assert brief["allergies"][0]["verification_status"] == "clinician_verified"
    assert brief["active_medications"][0]["name"] == "Metformin (synthetic)"
    assert [i["category"] for i in brief["recent_timeline"]] == ["diabetes", "encounters"]
    assert [c["module_type"] for c in brief["active_condition_cases"]] == ["diabetes"]
    assert [t["title"] for t in brief["open_care_tasks"]] == ["Synthetic HbA1c in 3 months"]
    assert [t["title"] for t in brief["tasks_needing_confirmation"]] == ["Synthetic eye exam"]
    assert brief["tasks_needing_confirmation"][0]["status"] == "status_unknown"
    assert len(brief["upcoming_appointments"]) == 1
    assert brief["withheld_sections"] == []
    # Oncology is outside the GP's scope: not even its existence may leak.
    assert "cancer" not in res.text.lower()
    assert "chemotherapy" not in res.text.lower()


def test_oncologist_brief_withholds_everything_outside_cancer(
    client: TestClient, world: World, coordination: CoordinationService, db_session: Session
) -> None:
    _seed_coordination(coordination, world, db_session)
    res = client.get(world.brief_url(), headers=world.oncologist.headers)
    assert res.status_code == 200, res.text
    brief = res.json()

    assert brief["allowed_categories"] == ["cancer", "profile"]
    assert brief["profile"]["display_name"] == "Salma Synthetic"
    assert brief["allergies"] is None
    assert brief["active_medications"] is None
    assert brief["open_care_tasks"] is None
    assert brief["tasks_needing_confirmation"] is None
    assert brief["upcoming_appointments"] is None
    assert brief["withheld_sections"] == [
        "allergies", "active_medications", "care_tasks", "upcoming_appointments",
    ]
    assert [i["title"] for i in brief["recent_timeline"]] == ["Synthetic chemotherapy session"]
    assert [c["id"] for c in brief["active_condition_cases"]] == [str(world.cancer_case_id)]
    assert "diabetes" not in res.text.lower()
    assert "metformin" not in res.text.lower()


def test_brief_labels_mock_sections_and_is_audited(
    client: TestClient, world: World, db_session: Session
) -> None:
    res = client.get(world.brief_url(), headers=world.gp.headers)
    assert res.status_code == 200
    assert res.json()["mock_sections"] == [
        "active_medications", "allergies", "condition_cases", "profile", "recent_timeline",
    ]  # care_tasks / appointments come from the real coordination module
    allowed = [r for r in _audit(db_session, world.pid)
               if r.action == "workspace.doctor_brief.read" and r.outcome == "allowed"]
    assert allowed and allowed[0].actor_user_id == world.gp.user_id


def test_unassigned_doctor_is_403_and_audited(
    client: TestClient, world: World, db_session: Session
) -> None:
    res = client.get(world.brief_url(), headers=world.unassigned.headers)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_RELATIONSHIP)
    denied = [r for r in _audit(db_session, world.pid)
              if r.outcome == "denied" and r.actor_user_id == world.unassigned.user_id]
    assert denied and denied[0].action == "workspace.doctor_brief.read"


@pytest.mark.parametrize("who", ["pharmacist", "clinic_staff", "patient"])
def test_non_clinicians_are_403_on_doctor_brief(
    client: TestClient, world: World, db_session: Session, who: str
) -> None:
    actor = getattr(world, who)
    res = client.get(world.brief_url(), headers=actor.headers)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)
    assert any(r.outcome == "denied" and r.actor_user_id == actor.user_id
               for r in _audit(db_session, world.pid))


def test_pharmacist_is_403_on_roster(client: TestClient, world: World) -> None:
    _assert_error(client.get(ROSTER, headers=world.pharmacist.headers), 403,
                  ErrorCode.ACCESS_DENIED_ROLE)


def test_revoking_a_share_grant_closes_the_brief(client: TestClient, world: World) -> None:
    before = client.get(world.brief_url(), headers=world.shared_doctor.headers)
    assert before.status_code == 200, before.text
    assert before.json()["allowed_categories"] == ["medications", "profile"]

    revoke = client.delete(
        f"/api/v1/patients/{world.pid}/access-grants/{world.share_grant_id}",
        headers=world.patient.headers,
    )
    assert revoke.status_code == 200, revoke.text
    after = client.get(world.brief_url(), headers=world.shared_doctor.headers)
    _assert_error(after, 403, ErrorCode.CONSENT_REVOKED_OR_EXPIRED)


def test_unknown_patient_is_404_for_related_doctor(
    client: TestClient, world: World, db_session: Session
) -> None:
    ghost = new_uuid()
    OrganizationService(db_session).assign_care_team_member(ghost, CareTeamAssignmentCreate(
        clinician_user_id=world.gp.user_id, organization_id=world.clinic_id,
        relationship_role="general_practitioner", allowed_categories=[DataCategory.PROFILE]))
    _assert_error(client.get(world.brief_url(ghost), headers=world.gp.headers), 404,
                  ErrorCode.RESOURCE_NOT_FOUND)


# ---------------------------------------------------------------------------------------------
# Doctor roster
# ---------------------------------------------------------------------------------------------


def test_roster_lists_live_relationships_and_flags_unknown_follow_ups(
    client: TestClient, world: World, coordination: CoordinationService, db_session: Session
) -> None:
    _seed_coordination(coordination, world, db_session)
    res = client.get(ROSTER, headers=world.gp.headers)
    assert res.status_code == 200, res.text
    items = res.json()["items"]

    # Stale directory link dropped; patient with an unknown follow-up first.
    assert [i["display_name"] for i in items] == ["Salma Synthetic", "Hedi Synthetic"]
    salma = items[0]
    assert salma["tasks_needing_confirmation"] == 1
    assert salma["open_task_count"] == 1
    assert salma["next_appointment_at"] is not None
    assert "care_team_directory" in res.json()["mock_sections"]
    assert any(r.action == "workspace.doctor_roster.read" for r in _audit(db_session, world.pid))


def test_roster_respects_each_patients_scope(client: TestClient, world: World) -> None:
    res = client.get(ROSTER, headers=world.oncologist.headers)
    assert res.status_code == 200, res.text
    [item] = res.json()["items"]
    assert item["display_name"] == "Salma Synthetic"
    assert item["open_task_count"] is None  # care_tasks not in the oncologist's scope
    assert item["next_appointment_at"] is None


# ---------------------------------------------------------------------------------------------
# Pharmacy dispense history
# ---------------------------------------------------------------------------------------------


def test_pharmacist_sees_own_pharmacy_log_only_with_minimal_fields(
    client: TestClient, world: World
) -> None:
    res = client.get(HISTORY, headers=world.pharmacist.headers, params={"limit": 2})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["pharmacy_org_id"] == str(world.pharmacy_id)
    assert body["total"] == 3 and body["has_more"] is True and body["is_mock"] is True
    assert [i["drug_name"] for i in body["items"]] == [
        "Amlodipine (synthetic)", "Atorvastatin (synthetic)",
    ]
    assert "Other pharmacy drug" not in res.text
    for item in body["items"]:
        assert "patient_id" not in item
        assert item["patient_reference"] == "S. S."
    assert set(body["items"][0]) == {
        "dispense_id", "prescription_id", "dispensed_at", "drug_name", "dose_text",
        "quantity_dispensed", "remaining_quantity", "dispense_type", "dispensed_by_user_id",
        "patient_reference",
    }


@pytest.mark.parametrize("who", ["gp", "clinic_staff", "patient"])
def test_non_pharmacists_are_403_on_dispense_history(
    client: TestClient, world: World, who: str
) -> None:
    _assert_error(client.get(HISTORY, headers=getattr(world, who).headers), 403,
                  ErrorCode.ACCESS_DENIED_ROLE)


def test_pharmacist_role_outside_a_pharmacy_org_is_403(client: TestClient, world: World) -> None:
    res = client.get(HISTORY, headers=world.pharmacist_at_clinic.headers)
    _assert_error(res, 403, ErrorCode.ACCESS_DENIED_ROLE)
    assert "not a pharmacy" in res.json()["error"]["message"]
