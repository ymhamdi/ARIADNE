"""Administration API: role guard, statistics, accounts, doctor verification, directory
management and audit log. Administrators never receive medical content."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import today_tunis, utcnow
from app.models import (
    AIInteraction,
    AIKind,
    AIStatus,
    AuditLog,
    AuditOutcome,
    CenterVerification,
    HealthcareCenter,
    Role,
    User,
)
from app.services import access
from app.services.rate_limit import reset_login_limiter
from tests.factories import (
    DEFAULT_PASSWORD,
    auth_headers,
    make_center,
    make_document,
    make_grant,
    make_user,
)

CENTER = {
    "name": "Centre Demo Admin (fictif)",
    "center_type": "medical_office",
    "governorate": "Sousse",
    "city": "Sousse",
    "source": "Saisie de demonstration (donnees fictives)",
}
# PUT is a full replacement: these fields are required so they can never be reset silently.
CENTER_PUT = {
    **CENTER,
    "languages": ["ar", "fr"],  # same as the creation default: not a change
    "verification_status": "unverified",
    "is_active": True,
}
SERVICE = {
    "specialty_code": "cardiology",
    "name": "Consultation de cardiologie (demo)",
    "service_type": "consultation",
}
ADMIN_ENDPOINTS = [
    ("GET", "/api/admin/stats", None),
    ("GET", "/api/admin/users", None),
    ("PATCH", "/api/admin/users/1", {"is_active": False}),
    ("POST", "/api/admin/doctors/1/verification", {"status": "verified"}),
    ("GET", "/api/admin/centers", None),
    ("POST", "/api/admin/centers", CENTER),
    ("PUT", "/api/admin/centers/1", CENTER),
    ("DELETE", "/api/admin/centers/1", None),
    ("POST", "/api/admin/centers/1/verification", {"verification_status": "verified"}),
    ("POST", "/api/admin/centers/1/services", SERVICE),
    ("PUT", "/api/admin/services/1", SERVICE),
    ("DELETE", "/api/admin/services/1", None),
    ("GET", "/api/admin/audit", None),
]


@pytest.fixture(autouse=True)
def _fresh_login_limiter() -> Iterator[None]:
    reset_login_limiter()
    yield
    reset_login_limiter()


@pytest.fixture
def admin(db: Session) -> User:
    return make_user(db, role=Role.admin, full_name="Admin Fictif")


def _audit(db: Session, action: str) -> list[AuditLog]:
    db.expire_all()
    return list(db.scalars(select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.id)))


@pytest.mark.parametrize(("method", "path", "body"), ADMIN_ENDPOINTS)
def test_admin_endpoints_require_the_admin_role(
    client: TestClient, db: Session, method: str, path: str, body: dict[str, Any] | None
) -> None:
    assert client.request(method, path, json=body).status_code == 401
    for role in (Role.patient, Role.doctor, Role.caregiver):
        headers = auth_headers(make_user(db, role=role))
        r = client.request(method, path, json=body, headers=headers)
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden_role"


# ---- statistics ----------------------------------------------------------------------------------


def test_stats_on_a_small_fixture(client: TestClient, db: Session, admin: User) -> None:
    patient = make_user(db)
    inactive_patient = make_user(db, is_active=False)
    make_user(db, role=Role.doctor, verified=False)
    verified_doctor = make_user(db, role=Role.doctor)
    caregiver = make_user(db, role=Role.caregiver)
    make_center(db, specialty_codes=["cardiology", "dermatology"])
    verified = make_center(db, verification_status=CenterVerification.verified)
    verified.services[0].is_active = False
    make_center(db, verification_status=CenterVerification.rejected)
    make_center(db, is_active=False)
    secret = make_document(db, patient, text_content="Texte medical CONFIDENTIEL")
    make_document(db, patient)
    make_grant(db, patient, verified_doctor, documents=[secret])
    make_grant(db, patient, caregiver, share_followup=True, revoked_at=utcnow())
    make_grant(
        db,
        inactive_patient,
        caregiver,
        share_followup=True,
        expires_at=utcnow() - timedelta(days=1),
    )
    for kind, status, latency in [
        (AIKind.navigator, AIStatus.ok, 1000),
        (AIKind.navigator, AIStatus.ok, 3000),
        (AIKind.navigator, AIStatus.timeout, 120_000),
        (AIKind.document_summary, AIStatus.invalid_output, 800),
    ]:
        db.add(
            AIInteraction(
                kind=kind,
                model="llama3.1:8b",
                prompt_version="v1",
                status=status,
                latency_ms=latency,
            )
        )
    now = utcnow()
    db.add_all(
        [
            AuditLog(action="auth.login", created_at=now),
            AuditLog(action="access.denied", outcome=AuditOutcome.denied, created_at=now),
            AuditLog(action="auth.login", created_at=now - timedelta(days=2)),
            AuditLog(action="auth.login", created_at=now - timedelta(days=10)),
        ]
    )
    db.commit()

    r = client.get("/api/admin/stats", headers=auth_headers(admin))
    assert r.status_code == 200, r.text
    stats = r.json()
    assert stats["users_by_role"] == {"patient": 2, "doctor": 2, "caregiver": 1, "admin": 1}
    assert stats["doctors_pending_verification"] == 1
    assert stats["centers_total"] == 3  # active centres (the inactive one is "deleted")
    assert stats["centers_by_verification"] == {
        "synthetic_demo": 1,
        "unverified": 0,
        "verified": 1,
        "rejected": 1,
    }
    assert stats["services_total"] == 3  # active services of active centres
    assert stats["documents_total"] == 2
    assert stats["active_grants"] == 1
    assert stats["ai_by_kind"] == [
        {"kind": "navigator", "ok": 2, "failed": 1, "avg_latency_ms": 2000.0},
        {"kind": "document_summary", "ok": 0, "failed": 1, "avg_latency_ms": None},
        {"kind": "consultation_prep", "ok": 0, "failed": 0, "avg_latency_ms": None},
    ]
    days = stats["audit_last_7_days"]
    assert len(days) == 7 and days[-1]["date"] == today_tunis().isoformat()
    assert days[-1]["total"] == 2 and days[-1]["denied"] == 1
    assert days[-3]["total"] == 1 and sum(d["total"] for d in days) == 3
    assert "CONFIDENTIEL" not in r.text


# ---- accounts ------------------------------------------------------------------------------------


def test_users_list_filters_and_withholds_patient_profiles(
    client: TestClient, db: Session, admin: User
) -> None:
    patient = make_user(db, full_name="Amel Recherche", governorate="Tunis", birth_year=1980)
    make_user(db, role=Role.doctor, full_name="Dr Karim Fictif", verified=False)
    make_user(db, role=Role.caregiver, is_active=False)
    headers = auth_headers(admin)

    def page(**params: Any) -> dict[str, Any]:
        r = client.get("/api/admin/users", headers=headers, params=params)
        assert r.status_code == 200, r.text
        return r.json()

    everyone = page()
    assert everyone["total"] == 4
    assert all(u["patient_profile"] is None for u in everyone["items"])
    assert [u["id"] for u in page(role="patient")["items"]] == [patient.id]
    assert [u["id"] for u in page(q="RECHERCHE")["items"]] == [patient.id]
    assert page(is_active="false")["total"] == 1
    [doctor] = page(role="doctor")["items"]
    assert doctor["doctor_profile"]["verification_status"] == "pending"
    paged = page(limit=1, offset=1)
    assert paged["total"] == 4 and len(paged["items"]) == 1
    assert (
        client.get("/api/admin/users", headers=headers, params={"role": "root"}).status_code == 422
    )


def test_deactivation_blocks_tokens_and_login_until_reactivated(
    client: TestClient, db: Session, admin: User
) -> None:
    user = make_user(db, email="suspendu@example.com")
    old_headers = auth_headers(user)
    credentials = {"email": "suspendu@example.com", "password": DEFAULT_PASSWORD}
    url = f"/api/admin/users/{user.id}"
    r = client.patch(url, headers=auth_headers(admin), json={"is_active": False})
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401
    login = client.post("/api/auth/login", json=credentials)
    assert login.status_code == 403 and login.json()["error"]["code"] == "account_disabled"
    back = client.patch(url, headers=auth_headers(admin), json={"is_active": True})
    assert back.status_code == 200 and back.json()["is_active"] is True
    assert client.post("/api/auth/login", json=credentials).status_code == 200
    entries = _audit(db, "admin.user.update")
    assert [e.details["is_active"] for e in entries] == [False, True]
    assert entries[0].actor_id == admin.id and entries[0].patient_id == user.id


def test_admin_cannot_modify_self_and_user_errors(
    client: TestClient, db: Session, admin: User
) -> None:
    headers = auth_headers(admin)
    own = client.patch(f"/api/admin/users/{admin.id}", headers=headers, json={"is_active": False})
    assert own.status_code == 400 and own.json()["error"]["code"] == "cannot_modify_self"
    missing = client.patch("/api/admin/users/999999", headers=headers, json={"is_active": False})
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "user_not_found"
    assert client.patch(f"/api/admin/users/{admin.id}", headers=headers, json={}).status_code == 422
    db.expire_all()
    assert db.get(User, admin.id).is_active is True


def test_doctor_verification_changes_grant_eligibility(
    client: TestClient, db: Session, admin: User
) -> None:
    doctor = make_user(db, role=Role.doctor, verified=False)
    assert not access.is_eligible_grantee(doctor)
    headers = auth_headers(admin)
    url = f"/api/admin/doctors/{doctor.id}/verification"
    verified = client.post(
        url, headers=headers, json={"status": "verified", "note": "Controle demo"}
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["doctor_profile"]["verification_status"] == "verified"
    assert verified.json()["doctor_profile"]["verified_at"] is not None
    db.expire_all()
    reloaded = db.get(User, doctor.id)
    assert access.is_eligible_grantee(reloaded)
    assert reloaded.doctor_profile.verified_by_id == admin.id
    assert reloaded.doctor_profile.verification_note == "Controle demo"

    rejected = client.post(url, headers=headers, json={"status": "rejected"})
    assert rejected.json()["doctor_profile"]["verified_at"] is None
    db.expire_all()
    assert not access.is_eligible_grantee(db.get(User, doctor.id))
    assert [e.details for e in _audit(db, "admin.doctor.verification")] == [
        {"status": "verified", "previous_status": "pending"},
        {"status": "rejected", "previous_status": "verified"},
    ]

    patient = make_user(db)
    not_doctor = client.post(
        f"/api/admin/doctors/{patient.id}/verification",
        headers=headers,
        json={"status": "verified"},
    )
    assert (
        not_doctor.status_code == 404 and not_doctor.json()["error"]["code"] == "doctor_not_found"
    )
    assert client.post(url, headers=headers, json={"status": "pending"}).status_code == 422


# ---- directory management ------------------------------------------------------------------------


def test_admin_centre_list_includes_rejected_inactive_and_inactive_services(
    client: TestClient, db: Session, admin: User
) -> None:
    visible = make_center(
        db, name="A visible (fictif)", specialty_codes=["cardiology", "dermatology"]
    )
    visible.services[1].is_active = False
    rejected = make_center(
        db, name="B rejete (fictif)", verification_status=CenterVerification.rejected
    )
    inactive = make_center(db, name="C inactif (fictif)", is_active=False)
    db.commit()
    headers = auth_headers(admin)

    def ids(**params: Any) -> list[int]:
        r = client.get("/api/admin/centers", headers=headers, params=params)
        assert r.status_code == 200, r.text
        return [c["id"] for c in r.json()["items"]]

    assert set(ids()) == {visible.id, rejected.id}
    assert set(ids(include_inactive="true")) == {visible.id, rejected.id, inactive.id}
    assert ids(verification="rejected") == [rejected.id]
    listing = client.get("/api/admin/centers", headers=headers).json()["items"]
    assert len(next(c for c in listing if c["id"] == visible.id)["services"]) == 2
    bad = client.get("/api/admin/centers", headers=headers, params={"governorate": "Atlantide"})
    assert bad.status_code == 422
    public = client.get("/api/directory/centers", headers=auth_headers(make_user(db))).json()
    assert [c["id"] for c in public["items"]] == [visible.id]


def test_admin_centre_lifecycle(client: TestClient, db: Session, admin: User) -> None:
    headers = auth_headers(admin)
    patient_headers = auth_headers(make_user(db))
    created = client.post(
        "/api/admin/centers",
        headers=headers,
        json={
            **CENTER,
            "governorate": "sousse",
            "languages": ["fr", "fr", "ar"],
            "wheelchair_accessible": True,
        },
    )
    assert created.status_code == 201, created.text
    centre = created.json()
    assert (centre["governorate"], centre["languages"], centre["verification_status"]) == (
        "Sousse",
        ["fr", "ar"],
        "unverified",
    )
    assert (
        centre["verified_at"] is None and centre["is_active"] is True and centre["services"] == []
    )
    url = f"/api/admin/centers/{centre['id']}"
    assert (
        client.get(f"/api/directory/centers/{centre['id']}", headers=patient_headers).status_code
        == 200
    )

    replaced = client.put(
        url,
        headers=headers,
        json={
            **CENTER_PUT,
            "name": "Centre Demo Renomme (fictif)",
            "verification_status": "verified",
        },
    )
    assert replaced.status_code == 200, replaced.text
    body = replaced.json()
    assert body["name"] == "Centre Demo Renomme (fictif)" and body["verified_at"] is not None
    assert body["wheelchair_accessible"] is None  # PUT is a full replacement

    assert client.delete(url, headers=headers).status_code == 204
    assert (
        client.get(f"/api/directory/centers/{centre['id']}", headers=patient_headers).status_code
        == 404
    )
    db.expire_all()
    assert db.get(HealthcareCenter, centre["id"]).is_active is False  # soft delete
    assert (
        client.put("/api/admin/centers/999999", headers=headers, json=CENTER_PUT).status_code == 404
    )
    partial = client.put(url, headers=headers, json=CENTER)  # omitted required fields → refused
    assert partial.status_code == 422
    assert client.delete("/api/admin/centers/999999", headers=headers).status_code == 404
    assert [
        len(_audit(db, f"admin.center.{verb}")) for verb in ("create", "update", "deactivate")
    ] == [
        1,
        1,
        1,
    ]
    assert _audit(db, "admin.center.update")[0].details == {  # languages: back to the default
        "fields": ["languages", "name", "verification_status", "wheelchair_accessible"]
    }


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({**CENTER, "governorate": "Atlantide"}, "governorate"),
        ({k: v for k, v in CENTER.items() if k != "source"}, "source"),
        ({**CENTER, "source_url": "ftp://exemple"}, "source_url"),
        ({**CENTER, "latitude": 123}, "latitude"),
        ({**CENTER, "languages": ["de"]}, "languages.0"),
    ],
)
def test_admin_centre_validation(
    client: TestClient, admin: User, payload: dict[str, Any], field: str
) -> None:
    r = client.post("/api/admin/centers", headers=auth_headers(admin), json=payload)
    assert r.status_code == 422
    assert field in {d["field"] for d in r.json()["error"]["details"]}


def test_centre_verification(client: TestClient, db: Session, admin: User) -> None:
    centre = make_center(db, verification_status=CenterVerification.unverified)
    headers = auth_headers(admin)
    url = f"/api/admin/centers/{centre.id}/verification"
    verified = client.post(
        url,
        headers=headers,
        json={
            "verification_status": "verified",
            "note": "Verifie par telephone (demo)",
            "source": "Appel de verification (demo)",
            "source_url": "https://example.com/annuaire",
        },
    )
    assert verified.status_code == 200, verified.text
    body = verified.json()
    assert body["verification_status"] == "verified" and body["verified_at"] is not None
    assert body["verification_note"] == "Verifie par telephone (demo)"
    assert (body["source"], body["source_url"]) == (
        "Appel de verification (demo)",
        "https://example.com/annuaire",
    )
    db.expire_all()
    assert db.get(HealthcareCenter, centre.id).verified_by_id == admin.id

    rejected = client.post(url, headers=headers, json={"verification_status": "rejected"})
    assert rejected.json()["verified_at"] is None and rejected.json()["verification_note"] is None
    assert rejected.json()["source"] == "Appel de verification (demo)"  # kept when not sent
    patient_headers = auth_headers(make_user(db))
    assert (
        client.get(f"/api/directory/centers/{centre.id}", headers=patient_headers).status_code
        == 404
    )
    assert client.post(url, headers=headers, json={"verification_status": "ok"}).status_code == 422
    missing = client.post(
        "/api/admin/centers/999999/verification",
        headers=headers,
        json={"verification_status": "verified"},
    )
    assert missing.status_code == 404
    assert [e.details for e in _audit(db, "admin.center.verification")] == [
        {"status": "verified", "previous_status": "unverified"},
        {"status": "rejected", "previous_status": "verified"},
    ]


def test_service_lifecycle(client: TestClient, db: Session, admin: User) -> None:
    centre = make_center(db, specialty_codes=[])
    headers = auth_headers(admin)
    created = client.post(
        f"/api/admin/centers/{centre.id}/services",
        headers=headers,
        json={
            **SERVICE,
            "availability_verified": True,
            "availability_info": "Lundi-vendredi (demo)",
        },
    )
    assert created.status_code == 201, created.text
    service = created.json()
    assert service["center_id"] == centre.id and service["specialty_name"] == "Cardiologie"
    assert service["availability_verified_at"] is not None and service["is_active"] is True
    url = f"/api/admin/services/{service['id']}"

    replaced = client.put(
        url, headers=headers, json={**SERVICE, "name": "Suivi cardiologique (demo)"}
    )
    assert replaced.status_code == 200
    assert replaced.json()["name"] == "Suivi cardiologique (demo)"
    assert replaced.json()["availability_verified_at"] is None  # false clears it
    assert replaced.json()["availability_info"] is None

    assert client.delete(url, headers=headers).status_code == 204
    patient_headers = auth_headers(make_user(db))
    public = client.get(f"/api/directory/centers/{centre.id}", headers=patient_headers).json()
    assert public["services"] == []
    [admin_view] = client.get("/api/admin/centers", headers=headers).json()["items"]
    assert [s["is_active"] for s in admin_view["services"]] == [False]

    unknown_specialty = client.post(
        f"/api/admin/centers/{centre.id}/services",
        headers=headers,
        json={**SERVICE, "specialty_code": "astrologie"},
    )
    assert unknown_specialty.status_code == 422
    no_centre = client.post("/api/admin/centers/999999/services", headers=headers, json=SERVICE)
    assert no_centre.status_code == 404
    missing = client.put("/api/admin/services/999999", headers=headers, json=SERVICE)
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "service_not_found"
    assert client.delete("/api/admin/services/999999", headers=headers).status_code == 404
    actions = ("create", "update", "deactivate")
    assert [len(_audit(db, f"admin.service.{verb}")) for verb in actions] == [1, 1, 1]


# ---- audit log -----------------------------------------------------------------------------------


def test_admin_audit_log_filters(client: TestClient, db: Session, admin: User) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    now = utcnow()
    db.add_all(
        [
            AuditLog(
                action="auth.login",
                actor_id=patient.id,
                actor_role=Role.patient,
                created_at=now - timedelta(minutes=3),
            ),
            AuditLog(
                action="shared.document.view",
                actor_id=doctor.id,
                actor_role=Role.doctor,
                patient_id=patient.id,
                resource_type="document",
                resource_id=7,
                details={"grant_id": 1},
                created_at=now - timedelta(minutes=2),
            ),
            AuditLog(
                action="access.denied",
                actor_id=doctor.id,
                actor_role=Role.doctor,
                patient_id=patient.id,
                outcome=AuditOutcome.denied,
                details={"reason": "no_active_grant"},
                created_at=now - timedelta(minutes=1),
            ),
        ]
    )
    db.commit()
    headers = auth_headers(admin)

    def actions(**params: Any) -> list[str]:
        r = client.get("/api/admin/audit", headers=headers, params=params)
        assert r.status_code == 200, r.text
        return [e["action"] for e in r.json()["items"]]

    assert actions() == ["access.denied", "shared.document.view", "auth.login"]  # newest first
    assert actions(actor_id=doctor.id) == ["access.denied", "shared.document.view"]
    assert actions(patient_id=patient.id, outcome="denied") == ["access.denied"]
    assert actions(action="auth.login") == ["auth.login"]
    page = client.get("/api/admin/audit", headers=headers, params={"limit": 1, "offset": 1}).json()
    assert page["total"] == 3 and [e["action"] for e in page["items"]] == ["shared.document.view"]
    newest = client.get("/api/admin/audit", headers=headers).json()["items"][0]
    assert newest["actor_name"] == doctor.full_name and "ip_address" not in newest
    assert (
        client.get("/api/admin/audit", headers=headers, params={"outcome": "x"}).status_code == 422
    )
