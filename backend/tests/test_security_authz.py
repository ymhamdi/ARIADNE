"""Security audit: authorization matrix — every API route x every role (docs/SECURITY.md §4).

Actors: anonymous, patient A (owner of every targeted record), patient B, verified doctor D1 with
an active grant from A, verified doctor D2 without grant, unverified doctor D3 holding a grant row
from A (e.g. verification withdrawn after the grant), caregiver C with a grant from A, admin.

Cells are checked in loops and reported together, so one run shows every broken cell.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models import (
    AccessPermission,
    AuditLog,
    AuditOutcome,
    ConsultationPreparation,
    MedicalDocument,
    PreparationStatus,
    Role,
    User,
)
from tests.factories import (
    auth_headers,
    make_center,
    make_document,
    make_grant,
    make_preparation,
    make_user,
)

# Synthetic "medical" text planted in patient A's records: it must never reach anyone else.
MARKER = "MARQUEUR-CONFIDENTIEL-7Q4"

PUBLIC, ANY, SELF_DELETE, PATIENT, GRANTEE, ADMIN = (
    "public",
    "any",
    "self_delete",
    "patient",
    "grantee",
    "admin",
)
ALLOWED_ROLES = {
    PATIENT: {Role.patient},
    GRANTEE: {Role.doctor, Role.caregiver},
    ADMIN: {Role.admin},
    SELF_DELETE: {Role.patient, Role.caregiver},
}

# Every route of the API (checked against the OpenAPI schema below) and who may call it.
ROUTES: dict[tuple[str, str], str] = {
    ("GET", "/api/health"): PUBLIC,
    ("POST", "/api/auth/register"): PUBLIC,
    ("POST", "/api/auth/login"): PUBLIC,
    ("GET", "/api/directory/specialties"): PUBLIC,
    ("GET", "/api/directory/governorates"): PUBLIC,
    ("POST", "/api/auth/logout"): ANY,
    ("GET", "/api/auth/me"): ANY,
    ("PATCH", "/api/users/me"): ANY,
    ("POST", "/api/users/me/password"): ANY,
    ("GET", "/api/ai/status"): ANY,
    ("GET", "/api/audit/mine"): ANY,
    ("GET", "/api/directory/centers"): ANY,
    ("GET", "/api/directory/centers/{center_id}"): ANY,
    ("DELETE", "/api/users/me"): SELF_DELETE,
    ("GET", "/api/documents"): PATIENT,
    ("POST", "/api/documents"): PATIENT,
    ("GET", "/api/documents/{document_id}"): PATIENT,
    ("PATCH", "/api/documents/{document_id}"): PATIENT,
    ("DELETE", "/api/documents/{document_id}"): PATIENT,
    ("GET", "/api/documents/{document_id}/file"): PATIENT,
    ("POST", "/api/documents/{document_id}/extract-text"): PATIENT,
    ("POST", "/api/documents/{document_id}/summarize"): PATIENT,
    ("GET", "/api/preparations"): PATIENT,
    ("POST", "/api/preparations"): PATIENT,
    ("GET", "/api/preparations/{preparation_id}"): PATIENT,
    ("PATCH", "/api/preparations/{preparation_id}"): PATIENT,
    ("DELETE", "/api/preparations/{preparation_id}"): PATIENT,
    ("POST", "/api/preparations/{preparation_id}/generate"): PATIENT,
    ("GET", "/api/consultations"): PATIENT,
    ("POST", "/api/consultations"): PATIENT,
    ("GET", "/api/consultations/{consultation_id}"): PATIENT,
    ("PATCH", "/api/consultations/{consultation_id}"): PATIENT,
    ("DELETE", "/api/consultations/{consultation_id}"): PATIENT,
    ("GET", "/api/care-plans"): PATIENT,
    ("POST", "/api/care-plans"): PATIENT,
    ("PATCH", "/api/care-plans/{care_plan_id}"): PATIENT,
    ("DELETE", "/api/care-plans/{care_plan_id}"): PATIENT,
    ("GET", "/api/appointments"): PATIENT,
    ("POST", "/api/appointments"): PATIENT,
    ("PATCH", "/api/appointments/{appointment_id}"): PATIENT,
    ("DELETE", "/api/appointments/{appointment_id}"): PATIENT,
    ("GET", "/api/reminders"): PATIENT,
    ("POST", "/api/reminders"): PATIENT,
    ("PATCH", "/api/reminders/{reminder_id}"): PATIENT,
    ("DELETE", "/api/reminders/{reminder_id}"): PATIENT,
    ("GET", "/api/care/timeline"): PATIENT,
    ("POST", "/api/navigator/search"): PATIENT,
    ("GET", "/api/sharing/doctors"): PATIENT,
    ("GET", "/api/sharing/grants"): PATIENT,
    ("POST", "/api/sharing/grants"): PATIENT,
    ("GET", "/api/sharing/grants/{grant_id}"): PATIENT,
    ("PATCH", "/api/sharing/grants/{grant_id}"): PATIENT,
    ("POST", "/api/sharing/grants/{grant_id}/revoke"): PATIENT,
    ("GET", "/api/shared/patients"): GRANTEE,
    ("GET", "/api/shared/patients/{patient_id}"): GRANTEE,
    ("GET", "/api/shared/patients/{patient_id}/documents"): GRANTEE,
    ("GET", "/api/shared/patients/{patient_id}/preparations"): GRANTEE,
    ("GET", "/api/shared/patients/{patient_id}/followup"): GRANTEE,
    ("POST", "/api/shared/patients/{patient_id}/care-plans"): GRANTEE,
    ("GET", "/api/shared/documents/{document_id}"): GRANTEE,
    ("GET", "/api/shared/documents/{document_id}/file"): GRANTEE,
    ("GET", "/api/shared/preparations/{preparation_id}"): GRANTEE,
    ("GET", "/api/shared/access-history"): GRANTEE,
    ("GET", "/api/admin/stats"): ADMIN,
    ("GET", "/api/admin/users"): ADMIN,
    ("PATCH", "/api/admin/users/{user_id}"): ADMIN,
    ("POST", "/api/admin/doctors/{user_id}/verification"): ADMIN,
    ("GET", "/api/admin/centers"): ADMIN,
    ("POST", "/api/admin/centers"): ADMIN,
    ("PUT", "/api/admin/centers/{center_id}"): ADMIN,
    ("DELETE", "/api/admin/centers/{center_id}"): ADMIN,
    ("POST", "/api/admin/centers/{center_id}/verification"): ADMIN,
    ("POST", "/api/admin/centers/{center_id}/services"): ADMIN,
    ("PUT", "/api/admin/services/{service_id}"): ADMIN,
    ("DELETE", "/api/admin/services/{service_id}"): ADMIN,
    ("GET", "/api/admin/audit"): ADMIN,
}


@dataclass
class World:
    a: User
    b: User
    d1: User  # verified doctor, active grant from A (everything allowed)
    d2: User  # verified doctor, no grant
    d3: User  # unverified doctor, grant row from A
    c: User  # caregiver, grant from A (documents + follow-up)
    admin: User
    ids: dict[str, int]  # A's resources, by path parameter name
    b_ids: dict[str, int]  # B's resources

    def url(self, path: str, ids: dict[str, int] | None = None) -> str:
        return path.format(**(ids or self.ids))


def _create(client: TestClient, user: User, path: str, body: dict[str, Any]) -> int:
    r = client.post(path, json=body, headers=auth_headers(user))
    assert r.status_code == 201, r.text
    return int(r.json()["id"])


def _records(client: TestClient, db: Session, patient: User, label: str) -> dict[str, int]:
    """Documents, preparations and follow-up rows of ``patient``, tagged with ``label``."""
    consultation = _create(
        client,
        patient,
        "/api/consultations",
        {"consulted_at": "2026-11-20T10:00:00", "reason": label, "notes": label},
    )
    care_plan = _create(
        client,
        patient,
        "/api/care-plans",
        {"title": f"Plan {label}", "instructions": label, "consultation_id": consultation},
    )
    appointment = _create(
        client,
        patient,
        "/api/appointments",
        {"scheduled_at": "2026-12-20T10:00:00", "notes": label, "care_plan_id": care_plan},
    )
    reminder = _create(
        client,
        patient,
        "/api/reminders",
        {
            "title": f"Rappel {label}",
            "remind_at": "2026-12-19T09:00:00",
            "appointment_id": appointment,
        },
    )
    document = make_document(db, patient, title=f"Bilan {label}", text_content=f"Texte {label}")
    ready = make_preparation(
        db,
        patient,
        title=f"Préparation {label}",
        content={"sections": [{"id": "R", "text": label}]},
    )
    return {
        "consultation_id": consultation,
        "care_plan_id": care_plan,
        "appointment_id": appointment,
        "reminder_id": reminder,
        "document_id": document.id,
        "preparation_id": ready.id,
        "patient_id": patient.id,
        "user_id": patient.id,
    }


@pytest.fixture
def world(client: TestClient, db: Session) -> World:
    a = make_user(db, full_name="Patiente A Fictive")
    b = make_user(db, full_name="Patient B Fictif")
    d1 = make_user(db, role=Role.doctor)
    d2 = make_user(db, role=Role.doctor)
    d3 = make_user(db, role=Role.doctor, verified=False)
    c = make_user(db, role=Role.caregiver)
    admin = make_user(db, role=Role.admin)
    ids = _records(client, db, a, MARKER)
    b_ids = _records(client, db, b, "dossier B")
    document = db.get(MedicalDocument, ids["document_id"])
    ready = db.get(ConsultationPreparation, ids["preparation_id"])
    draft = make_preparation(db, a, title=f"Brouillon {MARKER}", status=PreparationStatus.draft)
    grant = make_grant(
        db,
        a,
        d1,
        documents=[document],
        preparations=[ready, draft],
        share_followup=True,
        can_download=True,
        can_add_careplan=True,
    )
    make_grant(db, a, c, documents=[document], share_followup=True)
    make_grant(db, a, d3, documents=[document], share_followup=True)
    center = make_center(db)
    ids.update(
        grant_id=grant.id,
        draft_preparation_id=draft.id,
        center_id=center.id,
        service_id=center.services[0].id,
    )
    b_ids.update(center_id=center.id, service_id=center.services[0].id)
    return World(a, b, d1, d2, d3, c, admin, ids, b_ids)


def _call(client: TestClient, method: str, url: str, user: User | None, body: Any = None):
    headers = auth_headers(user) if user is not None else {}
    if method in ("POST", "PATCH", "PUT"):
        return client.request(method, url, json=body if body is not None else {}, headers=headers)
    return client.request(method, url, headers=headers)


# --------------------------------------------------------------------------------------------
# The catalogue covers every route
# --------------------------------------------------------------------------------------------


def test_route_catalogue_covers_every_api_route() -> None:
    paths = app.openapi()["paths"]
    served = {(m.upper(), p) for p, ops in paths.items() for m in ops}
    assert served == set(ROUTES), (
        f"missing from the matrix: {sorted(served - set(ROUTES))}; "
        f"stale: {sorted(set(ROUTES) - served)}"
    )


def test_no_route_serves_the_storage_directory_or_static_files() -> None:
    from app.core.config import get_settings

    storage = str(get_settings().storage_dir)
    for route in app.routes:
        assert "StaticFiles" not in type(getattr(route, "app", None)).__name__
        assert storage not in repr(getattr(route, "app", ""))
    assert all(not p.startswith(("/static", "/storage", "/files")) for _, p in ROUTES)


# --------------------------------------------------------------------------------------------
# Anonymous and bad tokens
# --------------------------------------------------------------------------------------------


def test_anonymous_and_forged_tokens_get_401_on_every_non_public_route(
    client: TestClient, world: World
) -> None:
    broken: list[str] = []
    forged = {"Authorization": "Bearer eyJhbGciOiJub25lIn0.eyJzdWIiOiIxIn0."}  # alg=none
    for (method, path), access_class in ROUTES.items():
        if access_class == PUBLIC:
            continue
        url = world.url(path)
        r = _call(client, method, url, None)
        if r.status_code != 401 or r.json()["error"]["code"] != "not_authenticated":
            broken.append(f"anonymous {method} {path} -> {r.status_code}")
        elif r.headers.get("www-authenticate") != "Bearer":
            broken.append(f"anonymous {method} {path}: no WWW-Authenticate")
        r = client.request(method, url, headers=forged)
        if r.status_code != 401:
            broken.append(f"alg=none token {method} {path} -> {r.status_code}")
    assert not broken, "\n".join(broken)


# --------------------------------------------------------------------------------------------
# Role matrix
# --------------------------------------------------------------------------------------------


def test_every_role_restricted_route_refuses_the_other_roles(
    client: TestClient, db: Session, world: World
) -> None:
    actors = {
        "patient B": world.b,
        "doctor without grant": world.d2,
        "unverified doctor": world.d3,
        "caregiver": world.c,
        "admin": world.admin,
    }
    broken: list[str] = []
    for (method, path), access_class in ROUTES.items():
        if access_class not in ALLOWED_ROLES:
            continue
        for label, actor in actors.items():
            allowed = actor.role in ALLOWED_ROLES[access_class]
            unverified_grantee = actor is world.d3 and access_class == GRANTEE
            if allowed and not unverified_grantee:
                continue
            r = _call(client, method, world.url(path), actor)
            expected = "doctor_not_verified" if unverified_grantee else "forbidden_role"
            if r.status_code != 403 or r.json()["error"]["code"] != expected:
                broken.append(f"{label}: {method} {path} -> {r.status_code} {r.text[:120]}")
    assert not broken, "\n".join(broken)
    # Nothing of A's was changed by the refused calls.
    db.expire_all()
    assert db.get(AccessPermission, world.ids["grant_id"]).is_active
    assert (
        client.get(
            world.url("/api/documents/{document_id}"), headers=auth_headers(world.a)
        ).status_code
        == 200
    )


def test_role_refusals_are_audited_with_the_route_template(
    client: TestClient, db: Session, world: World
) -> None:
    r = client.get(world.url("/api/documents/{document_id}"), headers=auth_headers(world.admin))
    assert r.status_code == 403
    entry = db.scalars(
        select(AuditLog).where(
            AuditLog.actor_id == world.admin.id, AuditLog.action == "access.denied"
        )
    ).one()
    assert entry.outcome == AuditOutcome.denied
    assert entry.details == {
        "reason": "role_not_allowed",
        "attempted_action": f"GET /api/documents/{world.ids['document_id']}",
    }
    assert entry.patient_id is None  # the target is not resolved for a role refusal


# --------------------------------------------------------------------------------------------
# IDOR: patient B on every {id} route of patient A
# --------------------------------------------------------------------------------------------

IDOR_BODIES: dict[tuple[str, str], dict[str, Any]] = {
    ("PATCH", "/api/documents/{document_id}"): {"title": "Pirate"},
    ("PATCH", "/api/preparations/{preparation_id}"): {"title": "Pirate"},
    ("PATCH", "/api/consultations/{consultation_id}"): {"notes": "Pirate"},
    ("PATCH", "/api/care-plans/{care_plan_id}"): {"title": "Pirate"},
    ("PATCH", "/api/appointments/{appointment_id}"): {"notes": "Pirate"},
    ("PATCH", "/api/reminders/{reminder_id}"): {"title": "Pirate"},
    ("PATCH", "/api/sharing/grants/{grant_id}"): {"can_download": False},
}


def test_patient_b_gets_404_on_every_id_route_of_patient_a(
    client: TestClient, db: Session, world: World
) -> None:
    broken: list[str] = []
    targeted = [
        (method, path)
        for (method, path), access_class in ROUTES.items()
        if access_class == PATIENT and "{" in path
    ]
    assert len(targeted) == 22  # documents 6, preparations 4, consultations 3, care 6, grants 3
    for method, path in targeted:
        r = _call(client, method, world.url(path), world.b, IDOR_BODIES.get((method, path)))
        if r.status_code != 404:
            broken.append(f"{method} {path} -> {r.status_code} {r.text[:120]}")
        elif MARKER in r.text:
            broken.append(f"{method} {path}: 404 body leaks A's data")
    assert not broken, "\n".join(broken)
    # A's records are intact.
    ha = auth_headers(world.a)
    for path in (
        "/api/documents/{document_id}",
        "/api/preparations/{preparation_id}",
        "/api/consultations/{consultation_id}",
        "/api/sharing/grants/{grant_id}",
    ):
        r = client.get(world.url(path), headers=ha)
        assert r.status_code == 200 and "Pirate" not in r.text, path
    assert client.get("/api/care-plans", headers=ha).json()[0]["title"] == f"Plan {MARKER}"
    assert client.get("/api/reminders", headers=ha).json()[0]["title"] == f"Rappel {MARKER}"
    assert client.get("/api/appointments", headers=ha).json()[0]["notes"] == MARKER
    db.expire_all()
    grant = db.get(AccessPermission, world.ids["grant_id"])
    assert grant.is_active and grant.can_download


def test_lists_of_patient_b_never_contain_patient_a_records(
    client: TestClient, world: World
) -> None:
    hb = auth_headers(world.b)
    for path in (
        "/api/documents",
        "/api/preparations",
        "/api/consultations",
        "/api/care-plans",
        "/api/appointments",
        "/api/reminders",
        "/api/care/timeline",
        "/api/sharing/grants",
        "/api/audit/mine",
        f"/api/documents?consultation_id={world.ids['consultation_id']}",
    ):
        r = client.get(path, headers=hb)
        assert r.status_code == 200 and MARKER not in r.text, path


def test_references_to_another_patients_records_are_refused(
    client: TestClient, db: Session, world: World
) -> None:
    """B cannot attach A's records to his own (they would then show up in his timeline, his
    preparation prompts or a grant he controls)."""
    hb = auth_headers(world.b)
    a = world.ids
    attempts = [
        (
            "POST",
            "/api/care-plans",
            {"title": "x" * 3, "instructions": "x", "consultation_id": a["consultation_id"]},
        ),
        (
            "POST",
            "/api/appointments",
            {"scheduled_at": "2026-12-21T10:00:00", "care_plan_id": a["care_plan_id"]},
        ),
        (
            "POST",
            "/api/reminders",
            {
                "title": "Rappel",
                "remind_at": "2026-12-19T09:00:00",
                "appointment_id": a["appointment_id"],
            },
        ),
        (
            "POST",
            "/api/reminders",
            {
                "title": "Rappel",
                "remind_at": "2026-12-19T09:00:00",
                "care_plan_id": a["care_plan_id"],
            },
        ),
        (
            "PATCH",
            f"/api/documents/{world.b_ids['document_id']}",
            {"consultation_id": a["consultation_id"]},
        ),
        (
            "PATCH",
            f"/api/care-plans/{world.b_ids['care_plan_id']}",
            {"consultation_id": a["consultation_id"]},
        ),
        (
            "PATCH",
            f"/api/appointments/{world.b_ids['appointment_id']}",
            {"care_plan_id": a["care_plan_id"]},
        ),
        (
            "PATCH",
            f"/api/reminders/{world.b_ids['reminder_id']}",
            {"appointment_id": a["appointment_id"]},
        ),
        (
            "POST",
            "/api/preparations",
            {"title": "Prép", "inputs": {"reason": "Contrôle", "document_ids": [a["document_id"]]}},
        ),
        (
            "POST",
            "/api/preparations",
            {
                "title": "Prép",
                "inputs": {"reason": "Contrôle", "consultation_ids": [a["consultation_id"]]},
            },
        ),
        (
            "POST",
            "/api/preparations",
            {
                "title": "Prép",
                "appointment_id": a["appointment_id"],
                "inputs": {"reason": "Contrôle"},
            },
        ),
        (
            "PATCH",
            f"/api/preparations/{world.b_ids['preparation_id']}",
            {"inputs": {"reason": "Contrôle", "document_ids": [a["document_id"]]}},
        ),
        (
            "POST",
            "/api/sharing/grants",
            {"grantee_id": world.d2.id, "document_ids": [a["document_id"]]},
        ),
        (
            "POST",
            "/api/sharing/grants",
            {"grantee_id": world.d2.id, "preparation_ids": [a["preparation_id"]]},
        ),
    ]
    broken = []
    for method, url, body in attempts:
        r = client.request(method, url, json=body, headers=hb)
        if r.status_code != 404:
            broken.append(f"{method} {url} {body} -> {r.status_code} {r.text[:120]}")
    r = client.post(
        "/api/documents",
        headers=hb,
        files={"file": ("a.png", _png(), "image/png")},
        data={"title": "Photo", "category": "other", "consultation_id": str(a["consultation_id"])},
    )
    if r.status_code != 404:
        broken.append(f"upload with A's consultation -> {r.status_code}")
    assert not broken, "\n".join(broken)
    assert (
        db.scalars(select(AccessPermission).where(AccessPermission.patient_id == world.b.id)).all()
        == []
    )


def _png() -> bytes:
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def test_mass_assignment_cannot_change_role_status_or_verification(
    client: TestClient, db: Session, world: World
) -> None:
    r = client.patch(
        "/api/users/me",
        json={
            "role": "admin",
            "is_active": True,
            "token_version": 0,
            "email": "x@example.com",
            "doctor_profile": {"verification_status": "verified"},
            "full_name": "Nom Fictif",
        },
        headers=auth_headers(world.d3),
    )
    assert r.status_code == 200
    db.expire_all()
    d3 = db.get(User, world.d3.id)
    assert d3.role == Role.doctor and d3.email != "x@example.com"
    assert d3.doctor_profile.verification_status.value == "pending"
    r = client.post(
        "/api/auth/register",
        json={
            "email": "admin.pirate@example.com",
            "password": "Password1234",
            "full_name": "Admin Pirate",
            "role": "admin",
        },
    )
    assert r.status_code == 422
    r = client.post(
        "/api/auth/register",
        json={
            "email": "dr.pirate@example.com",
            "password": "Password1234",
            "full_name": "Dr Pirate",
            "role": "doctor",
            "specialty_code": "cardiology",
            "verification_status": "verified",
        },
    )
    assert r.status_code == 201
    assert r.json()["user"]["doctor_profile"]["verification_status"] == "pending"


# --------------------------------------------------------------------------------------------
# Grantees: no grant, unverified, crossing to another patient
# --------------------------------------------------------------------------------------------

GRANTEE_ID_ROUTES = [(m, p) for (m, p), cls in ROUTES.items() if cls == GRANTEE and "{" in p]


def test_verified_doctor_without_grant_gets_404_and_every_refusal_is_audited(
    client: TestClient, db: Session, world: World
) -> None:
    broken = []
    body = {"title": "Consigne", "instructions": "Texte"}
    for method, path in GRANTEE_ID_ROUTES:
        r = _call(client, method, world.url(path), world.d2, body)
        if r.status_code != 404 or MARKER in r.text:
            broken.append(f"{method} {path} -> {r.status_code}")
    assert not broken, "\n".join(broken)
    hd2 = auth_headers(world.d2)
    assert client.get("/api/shared/patients", headers=hd2).json() == []
    denied = db.scalars(
        select(AuditLog).where(AuditLog.actor_id == world.d2.id, AuditLog.action == "access.denied")
    ).all()
    assert len(denied) == len(GRANTEE_ID_ROUTES)
    assert all(e.patient_id == world.a.id for e in denied)
    # ... and patient A sees each attempt in her own access log.
    mine = client.get("/api/audit/mine?limit=200", headers=auth_headers(world.a)).json()["items"]
    assert sum(1 for e in mine if e["actor_id"] == world.d2.id) == len(GRANTEE_ID_ROUTES)


def test_grant_from_a_never_opens_patient_b(client: TestClient, world: World) -> None:
    hd1 = auth_headers(world.d1)
    b = world.b_ids
    for path in (
        f"/api/shared/patients/{world.b.id}",
        f"/api/shared/patients/{world.b.id}/documents",
        f"/api/shared/patients/{world.b.id}/preparations",
        f"/api/shared/patients/{world.b.id}/followup",
        f"/api/shared/documents/{b['document_id']}",
        f"/api/shared/documents/{b['document_id']}/file",
        f"/api/shared/preparations/{b['preparation_id']}",
    ):
        assert client.get(path, headers=hd1).status_code == 404, path
    r = client.post(
        f"/api/shared/patients/{world.b.id}/care-plans",
        json={"title": "Consigne", "instructions": "Texte"},
        headers=hd1,
    )
    assert r.status_code == 404
    # The positive cells for comparison: A's data is readable with A's grant.
    a = world.ids
    for path in (
        f"/api/shared/patients/{world.a.id}",
        f"/api/shared/patients/{world.a.id}/documents",
        f"/api/shared/patients/{world.a.id}/preparations",
        f"/api/shared/patients/{world.a.id}/followup",
        f"/api/shared/documents/{a['document_id']}",
        f"/api/shared/preparations/{a['preparation_id']}",
    ):
        assert client.get(path, headers=hd1).status_code == 200, path
    # The draft listed in the grant stays invisible.
    assert (
        client.get(f"/api/shared/preparations/{a['draft_preparation_id']}", headers=hd1).status_code
        == 404
    )
    listed = client.get(f"/api/shared/patients/{world.a.id}/preparations", headers=hd1).json()
    assert [p["id"] for p in listed] == [a["preparation_id"]]


def test_caregiver_cannot_write_care_plans_or_read_unshared_sections(
    client: TestClient, world: World
) -> None:
    hc = auth_headers(world.c)
    r = client.post(
        f"/api/shared/patients/{world.a.id}/care-plans",
        json={"title": "Consigne", "instructions": "Texte"},
        headers=hc,
    )
    assert r.status_code == 403 and r.json()["error"]["code"] == "careplan_not_permitted"
    r = client.get(f"/api/shared/documents/{world.ids['document_id']}/file", headers=hc)
    assert r.status_code == 403 and r.json()["error"]["code"] == "download_not_permitted"
    r = client.get(f"/api/shared/preparations/{world.ids['preparation_id']}", headers=hc)
    assert r.status_code == 404


# --------------------------------------------------------------------------------------------
# Administrators never receive medical content
# --------------------------------------------------------------------------------------------


def test_admin_responses_contain_no_medical_content(
    client: TestClient, db: Session, world: World
) -> None:
    # Populate the audit log with reads of A's data first.
    hd1 = auth_headers(world.d1)
    client.get(f"/api/shared/documents/{world.ids['document_id']}", headers=hd1)
    client.get(f"/api/shared/patients/{world.a.id}/followup", headers=hd1)
    ha = auth_headers(world.admin)
    bodies = []
    for url in (
        "/api/admin/stats",
        "/api/admin/users?limit=200",
        f"/api/admin/users?q={world.a.full_name[:8]}",
        "/api/admin/audit?limit=200",
        f"/api/admin/audit?patient_id={world.a.id}&limit=200",
        "/api/admin/centers?limit=200",
    ):
        r = client.get(url, headers=ha)
        assert r.status_code == 200, url
        bodies.append(r.text)
    r = client.patch(f"/api/admin/users/{world.a.id}", json={"is_active": True}, headers=ha)
    assert r.status_code == 200 and r.json()["patient_profile"] is None
    bodies.append(r.text)
    for text in bodies:
        assert MARKER not in text
    users = client.get("/api/admin/users?limit=200", headers=ha).json()["items"]
    assert all(u["patient_profile"] is None for u in users)
    # Every audit detail in the database is free of medical text.
    for entry in db.scalars(select(AuditLog)):
        assert MARKER not in json.dumps(entry.details or {}, ensure_ascii=False)
