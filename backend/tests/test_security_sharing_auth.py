"""Security audit: grant lifecycle on every grantee route, tokens, throttling, configuration,
HTTP headers and repository hygiene (docs/SECURITY.md §4-§6)."""

from __future__ import annotations

import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import jwt
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import REPO_DIR, Settings, get_settings
from app.core.security import TOKEN_ISSUER
from app.core.time import utcnow
from app.models import AuditLog, Role, User
from tests.factories import (
    DEFAULT_PASSWORD,
    auth_headers,
    make_document,
    make_grant,
    make_preparation,
    make_user,
)

SECRET_TEXT = "MARQUEUR-CONFIDENTIEL-9Z2"


# --------------------------------------------------------------------------------------------
# Revoked / expired grants on EVERY grantee route
# --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("state", ["revoked", "expired"])
def test_inactive_grant_closes_every_grantee_route_and_is_audited(
    client: TestClient, db: Session, state: str
) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    doc = make_document(db, patient, text_content=SECRET_TEXT)
    prep = make_preparation(db, patient)
    past = utcnow() - timedelta(minutes=1)
    make_grant(
        db,
        patient,
        doctor,
        documents=[doc],
        preparations=[prep],
        share_followup=True,
        can_download=True,
        can_add_careplan=True,
        revoked_at=past if state == "revoked" else None,
        expires_at=past if state == "expired" else None,
    )
    h = auth_headers(doctor)
    reads = [
        f"/api/shared/patients/{patient.id}",
        f"/api/shared/patients/{patient.id}/documents",
        f"/api/shared/patients/{patient.id}/preparations",
        f"/api/shared/patients/{patient.id}/followup",
        f"/api/shared/documents/{doc.id}",
        f"/api/shared/documents/{doc.id}/file",
        f"/api/shared/preparations/{prep.id}",
    ]
    for url in reads:
        r = client.get(url, headers=h)
        assert r.status_code == 404 and r.json()["error"]["code"] == "no_active_grant", url
        assert SECRET_TEXT not in r.text
    r = client.post(
        f"/api/shared/patients/{patient.id}/care-plans",
        json={"title": "Consigne", "instructions": "Texte"},
        headers=h,
    )
    assert r.status_code == 404 and r.json()["error"]["code"] == "no_active_grant"
    assert client.get("/api/shared/patients", headers=h).json() == []
    denied = db.scalars(
        select(AuditLog).where(AuditLog.actor_id == doctor.id, AuditLog.action == "access.denied")
    ).all()
    assert len(denied) == len(reads) + 1
    assert {e.details["reason"] for e in denied} == {"no_active_grant"}
    assert all(e.patient_id == patient.id for e in denied)
    # The patient sees every refused attempt in her own access log.
    mine = client.get("/api/audit/mine?limit=200", headers=auth_headers(patient)).json()["items"]
    assert sum(1 for e in mine if e["actor_id"] == doctor.id) == len(reads) + 1


def test_preparation_reverted_to_draft_disappears_from_the_grant(
    client: TestClient, db: Session
) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    prep = make_preparation(db, patient)
    make_grant(db, patient, doctor, preparations=[prep])
    h = auth_headers(doctor)
    assert client.get(f"/api/shared/preparations/{prep.id}", headers=h).status_code == 200
    r = client.patch(
        f"/api/preparations/{prep.id}", json={"status": "draft"}, headers=auth_headers(patient)
    )
    assert r.status_code == 200, r.text
    assert client.get(f"/api/shared/preparations/{prep.id}", headers=h).status_code == 404
    assert client.get(f"/api/shared/patients/{patient.id}/preparations", headers=h).json() == []


def test_grantee_cannot_tell_an_unshared_document_from_a_missing_one(
    client: TestClient, db: Session
) -> None:
    stranger = make_user(db)
    doc = make_document(db, stranger)
    doctor = make_user(db, role=Role.doctor)
    h = auth_headers(doctor)
    existing = client.get(f"/api/shared/documents/{doc.id}", headers=h).json()["error"]["code"]
    missing = client.get(f"/api/shared/documents/{doc.id + 999}", headers=h).json()["error"]["code"]
    assert existing == missing


# --------------------------------------------------------------------------------------------
# Tokens
# --------------------------------------------------------------------------------------------


def _token(user: User, *, key: str | None = None, **claims: object) -> dict[str, str]:
    now = utcnow()
    payload: dict[str, object] = {
        "sub": str(user.id),
        "role": user.role.value,
        "ver": user.token_version,
        "iss": TOKEN_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
    }
    payload.update(claims)
    payload = {k: v for k, v in payload.items() if v is not None}
    token = jwt.encode(payload, key or get_settings().jwt_secret_key, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.filterwarnings("ignore:The HMAC key is")
def test_forged_expired_and_foreign_tokens_are_rejected(client: TestClient, db: Session) -> None:
    user = make_user(db)
    past = int((utcnow() - timedelta(minutes=1)).timestamp())
    cases = {
        "wrong key": _token(user, key="another-secret-key-0123456789abcdef-xyz"),
        "default dev key": _token(user, key="change-me"),
        "wrong issuer": _token(user, iss="someone-else"),
        "expired": _token(user, exp=past),
        "no exp": _token(user, exp=None),
        "non numeric sub": _token(user, sub="admin"),
        "unknown user": _token(user, sub="999999"),
        "old token version": _token(user, ver=user.token_version - 1),
    }
    for label, headers in cases.items():
        r = client.get("/api/auth/me", headers=headers)
        assert r.status_code == 401, label
    # The role claim is informative only: the role always comes from the database.
    r = client.get("/api/admin/stats", headers=_token(user, role="admin"))
    assert r.status_code == 403


def test_logout_revokes_the_token_server_side(client: TestClient, db: Session) -> None:
    user = make_user(db)
    headers = auth_headers(user)
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    r = client.get("/api/auth/me", headers=headers)  # replay of the token after logout
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_token"
    login = client.post("/api/auth/login", json={"email": user.email, "password": DEFAULT_PASSWORD})
    assert login.status_code == 200
    fresh = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=fresh).status_code == 200


def test_password_change_and_deactivation_revoke_existing_tokens(
    client: TestClient, db: Session
) -> None:
    patient = make_user(db)
    admin = make_user(db, role=Role.admin)
    old = auth_headers(patient)
    r = client.post(
        "/api/users/me/password",
        json={"current_password": DEFAULT_PASSWORD, "new_password": "NouveauSecret2026"},
        headers=old,
    )
    assert r.status_code == 204, r.text
    assert client.get("/api/documents", headers=old).status_code == 401
    db.expire_all()
    current = auth_headers(db.get(User, patient.id))
    assert client.get("/api/documents", headers=current).status_code == 200
    r = client.patch(
        f"/api/admin/users/{patient.id}", json={"is_active": False}, headers=auth_headers(admin)
    )
    assert r.status_code == 200
    assert client.get("/api/documents", headers=current).status_code == 401


def test_login_lockout_hides_whether_the_password_is_right(client: TestClient, db: Session) -> None:
    user = make_user(db)
    attempts = get_settings().login_max_attempts
    for _ in range(attempts):
        r = client.post("/api/auth/login", json={"email": user.email, "password": "Mauvais12345"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", json={"email": user.email, "password": DEFAULT_PASSWORD})
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
    assert "access_token" not in r.text


# --------------------------------------------------------------------------------------------
# Configuration, CORS, headers, logs
# --------------------------------------------------------------------------------------------


def test_production_refuses_insecure_secrets() -> None:
    good_key = Fernet.generate_key().decode()
    strong = "x" * 48
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="production",
            jwt_secret_key="change-me",
            document_encryption_key=good_key,
        )
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="production",
            jwt_secret_key="short-secret",
            document_encryption_key=good_key,
        )
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="production",
            jwt_secret_key=strong,
            document_encryption_key="",
        )
    ok = Settings(
        _env_file=None,
        environment="production",
        jwt_secret_key=strong,
        document_encryption_key=good_key,
    )
    assert ok.environment == "production"


def test_cors_allows_only_configured_origins(client: TestClient) -> None:
    allowed = get_settings().cors_origins[0]
    preflight = {
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    }
    r = client.options("/api/auth/me", headers={"Origin": allowed, **preflight})
    assert r.headers.get("access-control-allow-origin") == allowed
    assert "access-control-allow-credentials" not in r.headers
    r = client.options("/api/auth/me", headers={"Origin": "https://evil.example.com", **preflight})
    assert "access-control-allow-origin" not in r.headers
    r = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in r.headers


@pytest.mark.parametrize(
    ("method", "url", "status"),
    [
        ("GET", "/api/health", 200),
        ("GET", "/api/documents", 401),
        ("GET", "/api/does-not-exist", 404),
        ("POST", "/api/auth/login", 422),
    ],
)
def test_api_responses_carry_security_headers_and_no_store(
    client: TestClient, method: str, url: str, status: int
) -> None:
    r = client.request(method, url, json={} if method == "POST" else None)
    assert r.status_code == status
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["content-security-policy"].startswith("default-src 'none'")


def test_sql_errors_never_embed_bound_values(engine: Engine) -> None:
    """The 500 handler logs exceptions: SQLAlchemy must not print the bound medical text."""
    with engine.connect() as conn, pytest.raises(DBAPIError) as caught:
        conn.execute(text("SELECT * FROM no_such_table WHERE x = :v"), {"v": SECRET_TEXT})
    assert SECRET_TEXT not in str(caught.value)


# --------------------------------------------------------------------------------------------
# Repository hygiene and deployment configuration (read-only checks of committed files)
# --------------------------------------------------------------------------------------------


def _repo_file(relative: str) -> str:
    path = Path(REPO_DIR) / relative
    if not path.is_file():
        pytest.skip(f"{relative} not available in this checkout")
    return path.read_text(encoding="utf-8")


def test_no_secret_or_private_data_file_is_tracked() -> None:
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is not available")
    try:
        tracked = subprocess.run(  # noqa: S603 - fixed argv (git ls-files), no user input
            [git, "ls-files"], cwd=REPO_DIR, capture_output=True, text=True, check=True
        ).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    forbidden = [
        f
        for f in tracked
        if (Path(f).name.startswith(".env") and not f.endswith(".env.example"))
        or f.endswith((".pem", ".key", ".p12", ".pfx", ".db", ".sqlite", ".sqlite3"))
        or f.startswith(("backend/storage/", ".tools/"))
    ]
    assert forbidden == []
    example = _repo_file(".env.example")
    for name in ("JWT_SECRET_KEY", "DOCUMENT_ENCRYPTION_KEY", "POSTGRES_PASSWORD"):
        assert f"\n{name}=\n" in example, f"{name} must be empty in .env.example"
    ignored = _repo_file(".gitignore").splitlines()
    assert ".env" in ignored and "backend/storage/" in ignored


def test_service_worker_never_caches_the_api() -> None:
    config = _repo_file("frontend/vite.config.ts")
    assert "runtimeCaching: []" in config
    assert "navigateFallbackDenylist: [/^\\/api(?:\\/|$)/]" in config


def test_reverse_proxy_overwrites_x_forwarded_for() -> None:
    config = _repo_file("frontend/nginx.conf")
    assert "proxy_set_header X-Forwarded-For $remote_addr;" in config


def test_no_existence_oracle_for_preparations_or_unverified_doctors(
    client: TestClient, db: Session
) -> None:
    """Existing and missing ids must look the same to anyone who was never granted access."""
    from tests.factories import make_preparation

    stranger = make_user(db)
    prep = make_preparation(db, stranger)
    doc = make_document(db, stranger)
    verified = make_user(db, role=Role.doctor)
    pending = make_user(db, role=Role.doctor, verified=False)
    for user, expected in ((verified, 404), (pending, 403)):
        h = auth_headers(user)
        for path, rid in (("preparations", prep.id), ("documents", doc.id)):
            existing = client.get(f"/api/shared/{path}/{rid}", headers=h)
            missing = client.get(f"/api/shared/{path}/{rid + 999}", headers=h)
            assert existing.status_code == missing.status_code == expected
            assert existing.json()["error"]["code"] == missing.json()["error"]["code"]
