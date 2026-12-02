"""/audit/mine: the signed-in user's own access log."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Role
from app.services import access
from tests.factories import auth_headers, make_document, make_grant, make_user

MINE = "/api/audit/mine"


def test_audit_mine_returns_only_my_events(client: TestClient, db: Session) -> None:
    patient = make_user(db)
    other = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    document = make_document(db, patient)
    make_grant(db, patient, doctor, documents=[document])
    access.require_document_access(db, doctor, document.id)  # shared.document.view on patient
    with pytest.raises(AppError):  # access.denied about the other patient
        access.require_document_access(db, doctor, make_document(db, other).id)
    assert client.post("/api/auth/logout", headers=auth_headers(patient)).status_code == 204
    assert client.post("/api/auth/logout", headers=auth_headers(other)).status_code == 204

    db.refresh(patient)  # logout revoked the previous token (token_version bump)
    r = client.get(MINE, headers=auth_headers(patient))
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert [e["action"] for e in body["items"]] == ["auth.logout", "shared.document.view"]
    view = body["items"][1]
    assert (view["actor_id"], view["actor_name"], view["actor_role"], view["patient_id"]) == (
        doctor.id,
        doctor.full_name,
        "doctor",
        patient.id,
    )
    assert view["details"] == {"grant_id": view["details"]["grant_id"]} and "ip_address" not in view

    doctor_log = client.get(MINE, headers=auth_headers(doctor)).json()["items"]
    assert {e["action"] for e in doctor_log} == {"shared.document.view", "access.denied"}
    assert all(e["actor_id"] == doctor.id for e in doctor_log)


def test_audit_mine_pagination_auth_and_validation(client: TestClient, db: Session) -> None:
    user = make_user(db)
    for _ in range(3):  # each logout revokes the token: sign the next request with a fresh one
        db.refresh(user)
        assert client.post("/api/auth/logout", headers=auth_headers(user)).status_code == 204
    db.refresh(user)
    headers = auth_headers(user)
    page = client.get(MINE, headers=headers, params={"limit": 2, "offset": 2}).json()
    assert (page["total"], len(page["items"]), page["limit"], page["offset"]) == (3, 1, 2, 2)
    assert client.get(MINE).status_code == 401
    assert client.get(MINE, headers=headers, params={"limit": 0}).status_code == 422
    assert client.get(MINE, headers=headers, params={"limit": 201}).status_code == 422
