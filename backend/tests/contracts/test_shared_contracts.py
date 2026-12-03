"""Contract tests for canonical enums, error payloads, and domain event idempotency."""

from fastapi.testclient import TestClient

from app.events.bus import InProcessEventBus
from app.events.schemas import DomainEvent
from app.shared.enums import AIOutputStatus, VerificationStatus
from app.shared.errors import ErrorCode


def test_canonical_verification_and_ai_enums() -> None:
    assert {s.value for s in VerificationStatus} == {
        "self_reported",
        "ai_extracted",
        "patient_confirmed",
        "clinician_verified",
        "rejected",
    }
    assert {s.value for s in AIOutputStatus} == {
        "draft",
        "needs_review",
        "approved",
        "rejected",
    }


def test_event_bus_idempotency() -> None:
    bus = InProcessEventBus()
    calls: list[str] = []

    def handler(evt: DomainEvent) -> None:
        calls.append(str(evt.event_id))

    bus.subscribe("DocumentUploaded", "timeline_projection", handler)
    event = DomainEvent(
        event_name="DocumentUploaded",
        producer_module="documents",
        payload={"x": 1},
    )

    bus.publish(event)
    bus.publish(event)  # Duplicate publish of exact event_id must be ignored for same subscriber
    assert len(calls) == 1


def test_standard_error_envelope_on_missing_token_and_validation(client: TestClient) -> None:
    res = client.get("/api/v1/auth/me")
    assert res.status_code == 401
    body = res.json()
    assert body["error"]["code"] == ErrorCode.AUTH_TOKEN_MISSING.value
    assert "request_id" in body["error"]
    assert res.headers["X-Request-Id"] == body["error"]["request_id"]

    bad_reg = client.post(
        "/api/v1/auth/register",
        json={"display_name": "X", "password": "123"},
    )
    assert bad_reg.status_code == 422
    err_body = bad_reg.json()
    assert err_body["error"]["code"] == ErrorCode.SCHEMA_CONSTRAINT_FAILED.value
    assert "fields" in err_body["error"]["details"]
