"""Ollama client: /ai/status and the chat_json retry contract (fake transport)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from app.ai import client as ai_client
from app.ai.client import AIInvalidOutputError, chat_json
from app.ai.schemas import RawNavigatorCriteria, navigator_format
from app.ai.testing import FakeOllama, use_fake_ollama
from app.models import Role
from tests.factories import auth_headers, make_user


@pytest.fixture
def fake() -> Iterator[FakeOllama]:
    with use_fake_ollama() as scripted:
        yield scripted


def test_status_reachable_with_model(client, db, fake) -> None:
    caregiver = make_user(db, role=Role.caregiver)  # any signed-in role
    body = client.get("/api/ai/status", headers=auth_headers(caregiver)).json()
    assert body == {
        "ollama_reachable": True,
        "model": "llama3.1:8b",
        "model_available": True,
        "ollama_version": "0.0.0-fake",
        "message": body["message"],
    }
    assert "disponible" in body["message"]


def test_status_reachable_without_model(client, db, fake) -> None:
    fake.installed_models = ["mistral:7b"]
    body = client.get("/api/ai/status", headers=auth_headers(make_user(db))).json()
    assert body["ollama_reachable"] is True and body["model_available"] is False
    assert "ollama pull llama3.1:8b" in body["message"]


def test_status_unreachable_real_network_error(client, db) -> None:
    # no fake: the test settings point OLLAMA_BASE_URL to a closed local port
    body = client.get("/api/ai/status", headers=auth_headers(make_user(db))).json()
    assert body["ollama_reachable"] is False and body["model_available"] is False
    assert body["ollama_version"] is None and "injoignable" in body["message"]


def test_status_requires_authentication(client) -> None:
    assert client.get("/api/ai/status").status_code == 401


async def test_chat_json_retries_once_then_fails() -> None:
    with use_fake_ollama() as fake:
        fake.reply("not json", '{"requested_service": null}')
        with pytest.raises(AIInvalidOutputError) as error:
            await chat_json(
                system="s",
                user="u",
                schema=navigator_format(),
                parse=RawNavigatorCriteria.model_validate,
                max_output_tokens=50,
            )
        assert error.value.status_code == 502 and "missing" in error.value.reason
        assert len(fake.chat_payloads) == 2
        assert fake.chat_payloads[0]["messages"][1]["content"] == "u"
        assert fake.chat_payloads[1]["messages"][1]["content"].startswith("u\n\nRemarque")
    await ai_client.aclose_shared_client()


async def test_chat_json_bounds_num_predict_by_the_context_window() -> None:
    with use_fake_ollama() as fake:
        fake.reply(
            {
                "service_evidence": None,
                "requested_service": None,
                "location": None,
                "preferences": [],
                "out_of_scope": False,
            }
        )
        outcome = await chat_json(
            system="s" * 9000,
            user="u",
            schema=navigator_format(),
            parse=RawNavigatorCriteria.model_validate,
            max_output_tokens=4000,
        )
        assert outcome.attempts == 1 and outcome.output_tokens == 50
        assert fake.last_payload["options"]["num_predict"] < 4096 - 3000
    await ai_client.aclose_shared_client()
