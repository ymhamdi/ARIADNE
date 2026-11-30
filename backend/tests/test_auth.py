"""Registration, login (throttling, no account-enumeration oracle), logout and /auth/me."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog, AuditOutcome, Role, Specialty, User
from app.services import access, auth_service
from app.services.rate_limit import IP_ATTEMPTS_FACTOR, LoginRateLimiter, reset_login_limiter
from tests.factories import DEFAULT_PASSWORD, auth_headers, make_user

REGISTER = "/api/auth/register"
LOGIN = "/api/auth/login"
WRONG_PASSWORD = "Mauvais12345"


@pytest.fixture(autouse=True)
def _fresh_login_limiter() -> Iterator[None]:
    reset_login_limiter()
    yield
    reset_login_limiter()


def _register(client: TestClient, **overrides: Any):
    body = {
        "email": "amel.fictive@example.com",
        "password": "Motdepasse2026",
        "full_name": "Amel Fictive",
        "role": "patient",
        **overrides,
    }
    return client.post(REGISTER, json=body)


def _audit(db: Session, action: str) -> list[AuditLog]:
    db.expire_all()
    return list(db.scalars(select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.id)))


def _login(client: TestClient, email: str, password: str = DEFAULT_PASSWORD):
    return client.post(LOGIN, json={"email": email, "password": password})


# ---- registration -------------------------------------------------------------------------------


def test_register_patient_returns_token_profile_and_audit(client: TestClient, db: Session) -> None:
    r = _register(client, email="Amel.Fictive@Example.com", phone="+216 20 000 000")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().jwt_expire_minutes * 60
    user = body["user"]
    assert user["email"] == "amel.fictive@example.com" and user["role"] == "patient"
    assert user["patient_profile"] == {
        "birth_year": None,
        "governorate": None,
        "city": None,
        "accessibility_needs": [],
    }
    assert user["doctor_profile"] is None and user["last_login_at"] is not None
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["id"] == user["id"]
    [entry] = _audit(db, "auth.register")
    assert entry.actor_id == user["id"] and entry.details == {"role": "patient"}


def test_register_doctor_is_pending_and_not_an_eligible_grantee(
    client: TestClient, db: Session
) -> None:
    r = _register(
        client,
        email="dr.fictif@example.com",
        role="doctor",
        specialty_code="cardiology",
        license_number="DEMO-0001",
    )
    assert r.status_code == 201, r.text
    user = r.json()["user"]
    assert user["patient_profile"] is None
    assert user["doctor_profile"] == {
        "specialty_code": "cardiology",
        "specialty_name": "Cardiologie",
        "license_number": "DEMO-0001",
        "verification_status": "pending",
        "verified_at": None,
        "practice_center_id": None,
        "practice_center_name": None,
    }
    assert not access.is_eligible_grantee(db.get(User, user["id"]))


def test_register_caregiver_has_no_profile_and_ignores_doctor_fields(client: TestClient) -> None:
    r = _register(client, role="caregiver", specialty_code="cardiology", license_number="X-1")
    assert r.status_code == 201
    assert r.json()["user"]["doctor_profile"] is None
    assert r.json()["user"]["patient_profile"] is None


def test_register_duplicate_email_is_409(client: TestClient) -> None:
    assert _register(client).status_code == 201
    duplicate = _register(client, email="AMEL.FICTIVE@example.com", role="caregiver")
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "email_already_registered"


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"password": "motdepasselong"}, "password"),  # no digit
        ({"password": "court1"}, "password"),  # < 10 characters
        ({"password": "é1" * 40}, "password"),  # > 72 bytes (bcrypt limit)
        ({"role": "doctor"}, "request"),  # specialty required for doctors
        ({"role": "doctor", "specialty_code": "astrologie"}, "specialty_code"),
        ({"role": "admin"}, "role"),  # admins are never created publicly
        ({"email": "pas-un-email"}, "email"),
        ({"full_name": "A"}, "full_name"),
    ],
)
def test_register_validation(client: TestClient, overrides: dict[str, Any], field: str) -> None:
    r = _register(client, **overrides)
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "validation_error"
    assert field in {d["field"] for d in error["details"]}


def test_register_doctor_needs_an_active_specialty_in_the_table(
    client: TestClient, db: Session
) -> None:
    specialty = db.scalars(select(Specialty).where(Specialty.code == "oncology")).one()
    specialty.is_active = False
    db.commit()
    r = _register(client, role="doctor", specialty_code="oncology")
    assert r.status_code == 422
    assert r.json()["error"]["details"] == [
        {"field": "specialty_code", "message": "Spécialité inconnue ou inactive."}
    ]


# ---- login ---------------------------------------------------------------------------------------


def test_login_success_updates_last_login_and_audits(client: TestClient, db: Session) -> None:
    user = make_user(db, email="login.ok@example.com")
    r = _login(client, "Login.OK@example.com")
    assert r.status_code == 200, r.text
    assert r.json()["user"]["id"] == user.id and r.json()["user"]["last_login_at"] is not None
    [entry] = _audit(db, "auth.login")
    assert entry.actor_id == user.id and entry.ip_address == "testclient"


def test_unknown_email_and_wrong_password_are_indistinguishable(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = make_user(db, email="known@example.com")
    dummy_calls: list[str] = []
    monkeypatch.setattr(auth_service, "dummy_verify", dummy_calls.append)
    wrong = _login(client, "known@example.com", WRONG_PASSWORD)
    unknown = _login(client, "nobody@example.com", WRONG_PASSWORD)
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["error"]["code"] == "invalid_credentials"
    assert dummy_calls == [WRONG_PASSWORD]  # the unknown e-mail still costs a bcrypt check
    entries = _audit(db, "auth.login_failed")
    assert [(e.actor_id, e.outcome, e.details) for e in entries] == [
        (user.id, AuditOutcome.denied, {"reason": "bad_password"}),
        (None, AuditOutcome.denied, {"reason": "unknown_email"}),
    ]


def test_disabled_account_is_403_only_after_a_correct_password(
    client: TestClient, db: Session
) -> None:
    make_user(db, email="off@example.com", is_active=False)
    assert _login(client, "off@example.com", WRONG_PASSWORD).status_code == 401
    right = _login(client, "off@example.com")
    assert right.status_code == 403
    assert right.json()["error"]["code"] == "account_disabled"
    assert _audit(db, "auth.login_failed")[-1].details == {"reason": "account_disabled"}


def test_login_lockout_returns_429_with_retry_after(client: TestClient, db: Session) -> None:
    settings = get_settings()
    make_user(db, email="victim@example.com")
    make_user(db, email="neighbour@example.com")
    for _ in range(settings.login_max_attempts):
        assert _login(client, "victim@example.com", WRONG_PASSWORD).status_code == 401
    locked = _login(client, "victim@example.com")  # even the right password is not checked
    assert locked.status_code == 429
    error = locked.json()["error"]
    assert error["code"] == "too_many_attempts"
    retry_after = int(locked.headers["retry-after"])
    assert 0 < retry_after <= settings.login_lockout_minutes * 60
    assert error["details"] == {"retry_after_seconds": retry_after}
    assert _audit(db, "auth.login_failed")[-1].details == {"reason": "too_many_attempts"}
    # another account used from the same address is not locked (higher per-IP threshold)
    assert _login(client, "neighbour@example.com").status_code == 200


def test_successful_login_resets_the_email_counter(client: TestClient, db: Session) -> None:
    attempts = get_settings().login_max_attempts
    make_user(db, email="typo@example.com")
    for _ in range(2):
        for _ in range(attempts - 1):
            assert _login(client, "typo@example.com", WRONG_PASSWORD).status_code == 401
        assert _login(client, "typo@example.com").status_code == 200


def test_ip_counter_stops_password_spraying(client: TestClient, db: Session) -> None:
    from app.main import app

    make_user(db, email="sprayed@example.com")
    for n in range(get_settings().login_max_attempts * IP_ATTEMPTS_FACTOR):
        assert _login(client, f"spray{n}@example.com", WRONG_PASSWORD).status_code == 401
    assert _login(client, "sprayed@example.com").status_code == 429
    other_address = TestClient(app, client=("192.0.2.10", 50000))
    assert _login(other_address, "sprayed@example.com").status_code == 200


def test_rate_limiter_window_and_lock_expiry() -> None:
    now = [0.0]
    limiter = LoginRateLimiter(max_attempts=3, window_seconds=60, clock=lambda: now[0])
    assert limiter.ip_max_attempts == 3 * IP_ATTEMPTS_FACTOR
    limiter.register_failure("a@example.com", None)
    now[0] = 61.0  # the first failure has left the window
    limiter.register_failure("a@example.com", None)
    limiter.register_failure("A@Example.com", None)  # e-mail keys are case-insensitive
    assert limiter.retry_after("a@example.com", None) is None
    limiter.register_failure("a@example.com", None)
    assert limiter.retry_after("a@example.com", None) == 60
    now[0] = 120.5
    assert limiter.retry_after("a@example.com", None) == 1  # rounded up
    now[0] = 121.0
    assert limiter.retry_after("a@example.com", None) is None


def test_rate_limiter_ip_key_survives_a_success_but_not_a_reset() -> None:
    limiter = LoginRateLimiter(
        max_attempts=3, window_seconds=60, ip_max_attempts=4, clock=lambda: 0
    )
    for n in range(4):
        limiter.register_failure(f"user{n}@example.com", "203.0.113.7")
    assert limiter.retry_after("new@example.com", "203.0.113.7") == 60
    assert limiter.retry_after("new@example.com", "198.51.100.1") is None
    limiter.register_success("user3@example.com")
    assert limiter.retry_after("user3@example.com", "203.0.113.7") == 60
    limiter.reset()
    assert limiter.retry_after("user3@example.com", "203.0.113.7") is None


@pytest.mark.parametrize(
    "body",
    [
        {"email": "x@example.com"},
        {"email": "pas-un-email", "password": "Motdepasse2026"},
        {"email": "x@example.com", "password": ""},
    ],
)
def test_login_validation(client: TestClient, body: dict[str, str]) -> None:
    r = client.post(LOGIN, json=body)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


# ---- logout / me ---------------------------------------------------------------------------------


def test_logout_is_audited_and_needs_a_token(client: TestClient, db: Session) -> None:
    user = make_user(db)
    r = client.post("/api/auth/logout", headers=auth_headers(user))
    assert r.status_code == 204 and r.content == b""
    [entry] = _audit(db, "auth.logout")
    assert entry.actor_id == user.id and entry.outcome == AuditOutcome.success
    assert client.post("/api/auth/logout").status_code == 401


def test_me_returns_the_profile_and_rejects_bad_tokens(client: TestClient, db: Session) -> None:
    doctor = make_user(db, role=Role.doctor)
    r = client.get("/api/auth/me", headers=auth_headers(doctor))
    assert r.status_code == 200
    assert r.json()["doctor_profile"]["verification_status"] == "verified"
    assert client.get("/api/auth/me").status_code == 401
    garbage = client.get("/api/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert garbage.status_code == 401 and garbage.json()["error"]["code"] == "invalid_token"
