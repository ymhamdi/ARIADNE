"""Scripted fake Ollama server for the TEST-SUITE ONLY (never wired into the application).

``FakeOllama`` is an ``httpx2.MockTransport`` that answers ``/api/version``, ``/api/tags`` and
``/api/chat`` like the real server (same JSON shapes, same 404 error when the model is missing).
Chat replies are scripted in order with :meth:`FakeOllama.reply`:

* a ``dict``  → returned as the JSON ``message.content`` (``done_reason`` "stop");
* a ``str``   → returned verbatim as ``message.content`` (use it for malformed JSON);
* a callable  → called with the request payload, its result is rendered as above;
* ``FAIL_CONNECT`` / ``FAIL_TIMEOUT`` / ``FAIL_SERVER`` → connection refused, read timeout, 500.
"""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import httpx2

from app.ai import client as ai_client

FAIL_CONNECT = "__fail_connect__"
FAIL_TIMEOUT = "__fail_timeout__"
FAIL_SERVER = "__fail_server__"


class FakeOllama:
    def __init__(self, *, model: str = "llama3.1:8b", version: str = "0.0.0-fake") -> None:
        self.version = version
        self.installed_models: list[str] = [model]
        self.reachable = True
        self.replies: deque[Any] = deque()
        self.chat_payloads: list[dict[str, Any]] = []
        self.transport = httpx2.MockTransport(self._handle)

    def reply(self, *replies: Any) -> FakeOllama:
        self.replies.extend(replies)
        return self

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        if not self.reachable:
            raise httpx2.ConnectError("connection refused (fake)", request=request)
        path = request.url.path
        if request.method == "GET" and path == "/api/version":
            return httpx2.Response(200, json={"version": self.version})
        if request.method == "GET" and path == "/api/tags":
            models = [{"name": name, "model": name} for name in self.installed_models]
            return httpx2.Response(200, json={"models": models})
        if request.method == "POST" and path == "/api/chat":
            payload = json.loads(request.content)
            self.chat_payloads.append(payload)
            if payload.get("model") not in self.installed_models:
                return httpx2.Response(
                    404, json={"error": f"model '{payload.get('model')}' not found"}
                )
            if not self.replies:
                return httpx2.Response(500, json={"error": "fake: no scripted reply left"})
            return self._render(self.replies.popleft(), request, payload)
        return httpx2.Response(404, text="404 page not found")

    def _render(self, reply: Any, request: httpx2.Request, payload: dict[str, Any]) -> Any:
        if callable(reply):
            return self._render(reply(payload), request, payload)
        if reply == FAIL_CONNECT:
            raise httpx2.ConnectError("connection refused (fake)", request=request)
        if reply == FAIL_TIMEOUT:
            raise httpx2.ReadTimeout("read timeout (fake)", request=request)
        if reply == FAIL_SERVER:
            return httpx2.Response(500, json={"error": "llama runner process has terminated"})
        content = reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)
        return httpx2.Response(
            200,
            json={
                "model": payload.get("model"),
                "created_at": "2026-11-30T00:00:00Z",
                "message": {"role": "assistant", "content": content},
                "done": True,
                "done_reason": "stop",
                "prompt_eval_count": 100,
                "eval_count": 50,
            },
        )

    # helpers for assertions ---------------------------------------------------------------

    @property
    def last_payload(self) -> dict[str, Any]:
        return self.chat_payloads[-1]

    def last_message(self, role: str) -> str:
        return next(m["content"] for m in self.last_payload["messages"] if m["role"] == role)


@contextmanager
def use_fake_ollama(fake: FakeOllama | None = None) -> Iterator[FakeOllama]:
    """Route the shared AI client to a fake Ollama for the duration of the block."""
    fake = fake or FakeOllama()
    ai_client.configure(transport=fake.transport, base_url="http://fake-ollama.test")
    try:
        yield fake
    finally:
        ai_client.configure()
