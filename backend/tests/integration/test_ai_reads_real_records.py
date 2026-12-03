"""The AI endpoints answer from the patient's own records, never from built-in samples."""

import json
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.organizations.schemas import CareTeamAssignmentCreate, OrganizationMembershipCreate
from app.modules.organizations.service import OrganizationService
from app.shared.enums import ActorRole, DataCategory
from tests.helpers import auth_headers

SAMPLE_WORDS = (
    "penicillin",
    "metformin",
    "ondansetron",
    "hypertension",
    "carcinoma",
    "hba1c",
    "cbc",
)
DRAFTS = ("consultation-prep", "handover-draft")


def _register(client: TestClient, name: str) -> tuple[str, str]:
    session = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"{name.lower()}.ai@example.test",
            "password": "StrongPass123!",
            "display_name": f"{name} Synthetic",
        },
    ).json()
    return session["user"]["id"], session["access_token"]


def _patient(client: TestClient, name: str) -> tuple[str, dict[str, str]]:
    _, token = _register(client, name)
    headers = auth_headers(token, role=ActorRole.PATIENT)
    created = client.post(
        "/api/v1/patients", headers=headers, json={"first_name": name, "last_name": "Synthetic"}
    )
    assert created.status_code == 201, created.text
    return created.json()["patient"]["id"], headers


def _post(client: TestClient, path: str, headers: dict[str, str], body: dict) -> dict:
    res = client.post(f"/api/v1{path}", headers=headers, json=body)
    assert res.status_code in (200, 201), f"{path}: {res.text}"
    return res.json()


@pytest.mark.parametrize("draft", DRAFTS)
def test_empty_record_gives_an_empty_draft(client: TestClient, draft: str) -> None:
    patient_id, headers = _patient(client, "Empty")
    body = _post(client, f"/ai/patients/{patient_id}/{draft}", headers, {})
    text = json.dumps(body["output"]).lower()
    assert [word for word in SAMPLE_WORDS if word in text] == []
    assert body["citations"] == []

    flags = client.get(f"/api/v1/ai/patients/{patient_id}/coordination-flags", headers=headers)
    assert flags.status_code == 200
    assert flags.json()["flags"] == []


def test_drafts_use_the_record_within_the_doctors_scope(
    client: TestClient,
    db_session: Session,
    seed_admin_and_org,
) -> None:
    _, clinic_id = seed_admin_and_org()
    patient_id, patient = _patient(client, "Rania")
    _post(client, f"/patients/{patient_id}/allergies", patient, {"substance": "Latex"})

    orgs = OrganizationService(db_session)

    def doctor(name: str, categories: list[DataCategory]) -> dict[str, str]:
        user_id, token = _register(client, name)
        orgs.add_membership(
            clinic_id,
            OrganizationMembershipCreate(user_id=UUID(user_id), role=ActorRole.CLINICIAN),
        )
        orgs.assign_care_team_member(
            UUID(patient_id),
            CareTeamAssignmentCreate(
                clinician_user_id=UUID(user_id),
                organization_id=clinic_id,
                relationship_role="attending_clinician",
                allowed_categories=categories,
            ),
        )
        return auth_headers(token, role=ActorRole.CLINICIAN, org_id=clinic_id)

    full = doctor("Full", list(DataCategory))
    tasks_only = doctor("Tasks", [DataCategory.CARE_TASKS])

    base = f"/patients/{patient_id}"
    case_id = _post(client, f"{base}/condition-cases", full, {"module_type": "diabetes"})["id"]
    reading = {"value": 151, "unit": "mg/dL", "context": "fasting"}
    _post(client, f"/condition-cases/{case_id}/diabetes/glucose-readings", patient, reading)
    _post(client, f"{base}/medications", full, {"drug_name": "Gliclazide", "dose_text": "30 mg"})
    _post(client, f"{base}/care-tasks", full, {"title": "Foot exam", "task_type": "other"})

    for draft in DRAFTS:
        complete = json.dumps(_post(client, f"/ai{base}/{draft}", full, {})["output"])
        for expected in ("Latex", "Gliclazide 30 mg", "Foot exam", '"module_type": "diabetes"'):
            if draft == "handover-draft" and expected == "Gliclazide 30 mg":
                expected = "Gliclazide"
            assert expected in complete, f"{expected} missing from {draft}"

        limited = json.dumps(_post(client, f"/ai{base}/{draft}", tasks_only, {})["output"])
        assert "Foot exam" in limited
        for hidden in ("Latex", "Gliclazide", "diabetes"):
            assert hidden not in limited, f"{hidden} leaked into {draft}"
