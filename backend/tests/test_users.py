"""/users/me: profile update, password change and account deletion."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import (
    AccessPermission,
    AIInteraction,
    AIKind,
    AIStatus,
    AuditLog,
    AuditOutcome,
    ConsultationPreparation,
    MedicalDocument,
    Role,
    User,
)
from app.services import storage
from app.services.rate_limit import reset_login_limiter
from tests.factories import (
    DEFAULT_PASSWORD,
    auth_headers,
    make_document,
    make_grant,
    make_preparation,
    make_user,
)

ME = "/api/users/me"
PASSWORD = "/api/users/me/password"
NEW_PASSWORD = "NouveauMotdepasse9"


@pytest.fixture(autouse=True)
def _fresh_login_limiter() -> Iterator[None]:
    reset_login_limiter()
    yield
    reset_login_limiter()


def _audit(db: Session, action: str) -> list[AuditLog]:
    db.expire_all()
    return list(db.scalars(select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.id)))


def _login(client: TestClient, email: str, password: str):
    return client.post("/api/auth/login", json={"email": email, "password": password})


# ---- profile -------------------------------------------------------------------------------------


def test_patch_me_updates_account_and_patient_profile(client: TestClient, db: Session) -> None:
    patient = make_user(db, governorate="Tunis", city="La Marsa", birth_year=1990)
    headers = auth_headers(patient)
    r = client.patch(
        ME,
        headers=headers,
        json={
            "full_name": "  Amel Nouvelle ",
            "phone": "+216 71 000 000",
            "preferred_language": "ar",
            "patient_profile": {
                "governorate": "beja",
                "accessibility_needs": ["wheelchair_access", "wheelchair_access", "parking"],
            },
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["full_name"], body["phone"], body["preferred_language"]) == (
        "Amel Nouvelle",
        "+216 71 000 000",
        "ar",
    )
    assert body["patient_profile"] == {
        "birth_year": 1990,
        "governorate": "Béja",
        "city": "La Marsa",
        "accessibility_needs": ["wheelchair_access", "parking"],
    }
    # PATCH semantics: absent fields are kept, null clears an optional field
    again = client.patch(
        ME, headers=headers, json={"phone": None, "patient_profile": {"city": None}}
    )
    assert again.status_code == 200
    assert again.json()["phone"] is None and again.json()["full_name"] == "Amel Nouvelle"
    assert again.json()["patient_profile"]["city"] is None
    assert again.json()["patient_profile"]["governorate"] == "Béja"
    first, second = _audit(db, "user.update")
    assert first.details == {
        "fields": [
            "full_name",
            "patient_profile.accessibility_needs",
            "patient_profile.governorate",
            "phone",
            "preferred_language",
        ]
    }  # field names only, never the values
    assert second.details == {"fields": ["patient_profile.city", "phone"]}


def test_patient_profile_is_only_for_patients(client: TestClient, db: Session) -> None:
    doctor = make_user(db, role=Role.doctor)
    headers = auth_headers(doctor)
    r = client.patch(ME, headers=headers, json={"patient_profile": {"city": "Sfax"}})
    assert r.status_code == 400 and r.json()["error"]["code"] == "profile_not_applicable"
    renamed = client.patch(ME, headers=headers, json={"full_name": "Dr Nom Fictif"})
    assert renamed.status_code == 200 and renamed.json()["full_name"] == "Dr Nom Fictif"


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"patient_profile": {"governorate": "Atlantide"}}, "patient_profile.governorate"),
        ({"patient_profile": {"birth_year": 1850}}, "patient_profile.birth_year"),
        (
            {"patient_profile": {"accessibility_needs": ["teleportation"]}},
            "patient_profile.accessibility_needs.0",
        ),
        ({"full_name": None}, "full_name"),
        ({"preferred_language": "de"}, "preferred_language"),
        ({"phone": "abc"}, "phone"),
    ],
)
def test_patch_me_validation(
    client: TestClient, db: Session, payload: dict[str, Any], field: str
) -> None:
    r = client.patch(ME, headers=auth_headers(make_user(db)), json=payload)
    assert r.status_code == 422
    assert field in {d["field"] for d in r.json()["error"]["details"]}


def test_patch_me_requires_authentication(client: TestClient) -> None:
    assert client.patch(ME, json={"full_name": "Personne"}).status_code == 401


# ---- password ------------------------------------------------------------------------------------


def test_password_change_invalidates_previous_tokens(client: TestClient, db: Session) -> None:
    user = make_user(db, email="pwd@example.com")
    old_headers = auth_headers(user)
    r = client.post(
        PASSWORD,
        headers=old_headers,
        json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert r.status_code == 204
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401
    assert _login(client, "pwd@example.com", DEFAULT_PASSWORD).status_code == 401
    fresh = _login(client, "pwd@example.com", NEW_PASSWORD)
    assert fresh.status_code == 200
    token = fresh.json()["access_token"]
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    )
    [entry] = _audit(db, "user.password_change")
    assert entry.actor_id == user.id and entry.outcome == AuditOutcome.success
    assert entry.details is None


def test_password_change_errors(client: TestClient, db: Session) -> None:
    user = make_user(db)
    headers = auth_headers(user)
    wrong = client.post(
        PASSWORD,
        headers=headers,
        json={"current_password": "Mauvais12345", "new_password": NEW_PASSWORD},
    )
    assert wrong.status_code == 400
    assert wrong.json()["error"]["code"] == "invalid_current_password"
    weak = client.post(
        PASSWORD,
        headers=headers,
        json={"current_password": DEFAULT_PASSWORD, "new_password": "faible"},
    )
    assert weak.status_code == 422
    assert weak.json()["error"]["details"][0]["field"] == "new_password"
    anonymous = client.post(
        PASSWORD, json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD}
    )
    assert anonymous.status_code == 401
    [denied] = _audit(db, "user.password_change")
    assert denied.outcome == AuditOutcome.denied
    assert denied.details == {"reason": "invalid_current_password"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200  # token still valid


def test_password_confirmation_is_throttled(client: TestClient, db: Session) -> None:
    headers = auth_headers(make_user(db))
    wrong = {"current_password": "Mauvais12345", "new_password": NEW_PASSWORD}
    for _ in range(get_settings().login_max_attempts):
        assert client.post(PASSWORD, headers=headers, json=wrong).status_code == 400
    right = {"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD}
    locked = client.post(PASSWORD, headers=headers, json=right)
    assert locked.status_code == 429 and int(locked.headers["retry-after"]) > 0


# ---- account deletion ----------------------------------------------------------------------------


def test_patient_account_deletion_removes_data_and_files(client: TestClient, db: Session) -> None:
    patient = make_user(db, email="bye@example.com")
    doctor = make_user(db, role=Role.doctor)
    stored_filename = storage.save_file(b"%PDF-1.7 compte rendu fictif")
    document = make_document(db, patient, title="Analyse fictive")
    document.stored_filename = stored_filename
    no_file = make_document(db, patient, title="Sans fichier stocke")
    preparation = make_preparation(db, patient)
    grant = make_grant(db, patient, doctor, documents=[document], preparations=[preparation])
    interaction = AIInteraction(
        user_id=patient.id,
        kind=AIKind.document_summary,
        model="llama3.1:8b",
        prompt_version="v1",
        status=AIStatus.ok,
        latency_ms=900,
        input_chars=20,
        input_sha256="0" * 64,
        output={"summary": "résumé fictif"},
    )
    db.add(interaction)
    db.commit()

    r = client.request(
        "DELETE", ME, headers=auth_headers(patient), json={"password": DEFAULT_PASSWORD}
    )
    assert r.status_code == 204, r.text
    db.expunge_all()  # SQLAlchemy 2.1: get() on an expired instance of a deleted row raises
    assert db.get(User, patient.id) is None
    assert (
        db.get(MedicalDocument, document.id) is None and db.get(MedicalDocument, no_file.id) is None
    )
    assert db.get(ConsultationPreparation, preparation.id) is None
    assert db.get(AccessPermission, grant.id) is None
    assert db.get(User, doctor.id) is not None
    with pytest.raises(AppError) as gone:
        storage.read_file(stored_filename)
    assert gone.value.status_code == 404
    kept = db.get(AIInteraction, interaction.id)  # kept for statistics, without personal data
    assert (kept.user_id, kept.output, kept.input_sha256, kept.status) == (
        None,
        None,
        None,
        AIStatus.ok,
    )
    [entry] = _audit(db, "user.delete")
    assert entry.resource_id == patient.id and entry.actor_id is None
    assert entry.details == {"role": "patient", "documents_deleted": 2}
    assert _login(client, "bye@example.com", DEFAULT_PASSWORD).status_code == 401


def test_caregiver_account_deletion_removes_grants_to_them(client: TestClient, db: Session) -> None:
    patient = make_user(db)
    caregiver = make_user(db, role=Role.caregiver)
    grant = make_grant(db, patient, caregiver, share_followup=True)
    r = client.request(
        "DELETE", ME, headers=auth_headers(caregiver), json={"password": DEFAULT_PASSWORD}
    )
    assert r.status_code == 204
    db.expunge_all()
    assert db.get(AccessPermission, grant.id) is None and db.get(User, patient.id) is not None


def test_account_deletion_rules(client: TestClient, db: Session) -> None:
    patient = make_user(db)
    headers = auth_headers(patient)
    wrong = client.request("DELETE", ME, headers=headers, json={"password": "Mauvais12345"})
    assert wrong.status_code == 400
    assert wrong.json()["error"]["code"] == "invalid_current_password"
    assert client.request("DELETE", ME, headers=headers, json={}).status_code == 422
    assert client.request("DELETE", ME, json={"password": DEFAULT_PASSWORD}).status_code == 401
    db.expire_all()
    assert db.get(User, patient.id) is not None
    for role in (Role.doctor, Role.admin):
        other = make_user(db, role=role)
        r = client.request(
            "DELETE", ME, headers=auth_headers(other), json={"password": DEFAULT_PASSWORD}
        )
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden_role"
