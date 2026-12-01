"""Shared asynchronous client for the local Ollama server.

* One process-wide ``httpx2.AsyncClient`` (connections are reused and the model stays loaded
  thanks to ``keep_alive``) and one ``asyncio.Semaphore`` (``OLLAMA_MAX_CONCURRENCY`` generations
  at a time: an 8B model on a 6 GB GPU cannot serve parallel generations efficiently).
* :func:`chat_json` = ``POST /api/chat`` with ``stream=false``, ``format=<JSON schema>``
  (grammar-constrained decoding), temperature 0, a fixed seed and the SAME ``num_ctx`` for every
  task (a different ``num_ctx`` makes Ollama reload the model, ~30 s on the dev machine). The
  caller's parser validates the output; ONE corrective retry on malformed output, then
  :class:`AIInvalidOutputError`.
* Every failure is a typed :class:`AIError` (an ``AppError``) rendered by the API as
  503 ``ai_unavailable`` / ``ai_model_missing``, 504 ``ai_timeout`` or 502 ``ai_invalid_output``.
  Nothing is ever invented in place of a failed generation.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

import httpx2
from pydantic import ValidationError

from app.ai.prompts import RETRY_NOTE_FR
from app.core.config import get_settings
from app.core.errors import AppError
from app.models.enums import AIStatus
from app.schemas.navigator import AIStatusOut

T = TypeVar("T")

# Context window used for EVERY task (the runner loaded by `start-ollama.ps1 -WarmUp` uses the
# server default of 4096 tokens; sending another value would force a model reload).
NUM_CTX = 4096
SEED = 42
_CHARS_PER_TOKEN = 3.0  # conservative estimate (French/English, Llama 3 tokenizer)
_MIN_PREDICT = 128
_STATUS_TIMEOUT_SECONDS = 5.0
_CONNECT_TIMEOUT_SECONDS = 5.0


# --------------------------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------------------------


class AIError(AppError):
    """Base class of every AI failure (rendered by the global ``AppError`` handler)."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        ai_status: AIStatus,
        reason: str = "",
    ) -> None:
        super().__init__(status_code, code, message)
        self.ai_status = ai_status
        self.reason = reason  # short diagnostic for logs; never contains medical text


class AIUnavailableError(AIError):
    def __init__(self, *, reason: str = "connection", ai_status: AIStatus = AIStatus.unavailable):
        super().__init__(
            503,
            "ai_unavailable",
            "Le service d'IA local (Ollama) est indisponible. Réessayez plus tard ; "
            "les fonctions sans IA restent disponibles.",
            ai_status=ai_status,
            reason=reason,
        )


class AIModelMissingError(AIError):
    def __init__(self, model: str) -> None:
        super().__init__(
            503,
            "ai_model_missing",
            f"Le modèle d'IA « {model} » n'est pas installé sur le serveur Ollama "
            f"(commande : ollama pull {model}).",
            ai_status=AIStatus.unavailable,
            reason="model_missing",
        )


class AITimeoutError(AIError):
    def __init__(self, *, reason: str = "read_timeout") -> None:
        super().__init__(
            504,
            "ai_timeout",
            "Le service d'IA n'a pas répondu à temps. Réessayez ; "
            "les fonctions sans IA restent disponibles.",
            ai_status=AIStatus.timeout,
            reason=reason,
        )


class AIInvalidOutputError(AIError):
    def __init__(self, *, reason: str = "") -> None:
        super().__init__(
            502,
            "ai_invalid_output",
            "La réponse du modèle d'IA était invalide et a été rejetée : aucun résultat n'a "
            "été inventé. Réessayez.",
            ai_status=AIStatus.invalid_output,
            reason=reason,
        )


# --------------------------------------------------------------------------------------------
# Shared client (one per event loop; one loop in production)
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Override:
    transport: httpx2.AsyncBaseTransport | None = None
    base_url: str | None = None
    timeout: float | None = None


_override = _Override()
_client: httpx2.AsyncClient | None = None
_client_loop: asyncio.AbstractEventLoop | None = None
_semaphore: asyncio.Semaphore | None = None
_semaphore_loop: asyncio.AbstractEventLoop | None = None


def configure(
    *,
    transport: httpx2.AsyncBaseTransport | None = None,
    base_url: str | None = None,
    timeout: float | None = None,
) -> None:
    """Route the shared client elsewhere (tests: fake transport; real-model tests and the
    evaluation script: another base URL / a longer timeout). ``configure()`` resets everything."""
    global _override
    _override = _Override(transport, base_url.rstrip("/") if base_url else None, timeout)
    reset_client()


def reset_client() -> None:
    """Forget the current client and semaphore (they are recreated on next use)."""
    global _client, _client_loop, _semaphore, _semaphore_loop
    _client = _client_loop = _semaphore = _semaphore_loop = None


def _timeout_seconds() -> float:
    return _override.timeout or get_settings().ollama_timeout_seconds


def _get_client() -> httpx2.AsyncClient:
    global _client, _client_loop
    loop = asyncio.get_running_loop()
    if _client is None or _client.is_closed or _client_loop is not loop:
        timeout = _timeout_seconds()
        _client = httpx2.AsyncClient(
            base_url=_override.base_url or get_settings().ollama_base_url,
            timeout=httpx2.Timeout(timeout, connect=min(_CONNECT_TIMEOUT_SECONDS, timeout)),
            transport=_override.transport,
            trust_env=False,  # never route the local model through an environment proxy
        )
        _client_loop = loop
    return _client


def _get_semaphore() -> asyncio.Semaphore:
    global _semaphore, _semaphore_loop
    loop = asyncio.get_running_loop()
    if _semaphore is None or _semaphore_loop is not loop:
        _semaphore = asyncio.Semaphore(get_settings().ollama_max_concurrency)
        _semaphore_loop = loop
    return _semaphore


async def aclose_shared_client() -> None:
    """Close the shared client (called by the application lifespan on shutdown)."""
    global _client, _client_loop
    client, _client, _client_loop = _client, None, None
    if client is not None and not client.is_closed:
        # RuntimeError: client created in another (already closed) event loop
        with contextlib.suppress(RuntimeError):
            await client.aclose()


# --------------------------------------------------------------------------------------------
# Structured chat
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ChatOutcome(Generic[T]):
    value: T
    model: str
    latency_ms: int
    attempts: int
    prompt_tokens: int | None = None
    output_tokens: int | None = None


def _output_budget(*texts: str) -> int:
    """Tokens left for the answer once the prompt is in the context window (estimate)."""
    prompt_tokens = int(sum(len(t) for t in texts) / _CHARS_PER_TOKEN) + 32
    return max(_MIN_PREDICT, NUM_CTX - prompt_tokens)


def _describe(exc: Exception) -> str:
    """Short, content-free description of a parsing failure (fed back to the model)."""
    if isinstance(exc, ValidationError):
        parts = [
            f"{'.'.join(str(p) for p in err['loc']) or 'racine'} : {err['type']}"
            for err in exc.errors()[:3]
        ]
        return "schéma non respecté (" + "; ".join(parts) + ")"
    if isinstance(exc, json.JSONDecodeError):
        return "JSON invalide ou tronqué"
    return str(exc)[:160] or type(exc).__name__


def _message_content(body: dict[str, Any]) -> str:
    message = body.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return content if isinstance(content, str) else ""


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) else None


async def _post_chat(payload: dict[str, Any]) -> dict[str, Any]:
    client = _get_client()
    semaphore = _get_semaphore()
    try:
        await asyncio.wait_for(semaphore.acquire(), timeout=_timeout_seconds())
    except TimeoutError as exc:
        raise AITimeoutError(reason="queue_timeout") from exc
    try:
        response = await client.post("/api/chat", json=payload)
    except httpx2.ConnectTimeout as exc:
        raise AIUnavailableError(reason="connect_timeout") from exc
    except httpx2.TimeoutException as exc:
        raise AITimeoutError(reason=type(exc).__name__) from exc
    except httpx2.TransportError as exc:
        raise AIUnavailableError(reason=type(exc).__name__) from exc
    finally:
        semaphore.release()
    return _check_response(response, payload["model"])


def _check_response(response: httpx2.Response, model: str) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        body = None
    error = body.get("error") if isinstance(body, dict) else None
    if response.status_code == 404 and isinstance(error, str) and "not found" in error.lower():
        raise AIModelMissingError(model)
    if response.status_code >= 400 or not isinstance(body, dict) or error:
        raise AIUnavailableError(reason=f"http_{response.status_code}", ai_status=AIStatus.error)
    return body


async def chat_json(
    *,
    system: str,
    user: str,
    schema: dict[str, Any],
    parse: Callable[[dict[str, Any]], T],
    max_output_tokens: int,
) -> ChatOutcome[T]:
    """Ask the model for ONE JSON object constrained by ``schema`` and validated by ``parse``.

    ``parse`` raises ``ValueError``/``ValidationError`` on invalid output: the call is retried
    once with a corrective note (the note changes the prompt, so a deterministic model can give
    a different answer), then :class:`AIInvalidOutputError` is raised.
    """
    settings = get_settings()
    model = settings.ollama_model
    started = time.perf_counter()
    note = ""
    num_predict = max_output_tokens
    last_reason = ""
    for attempt in (1, 2):
        user_content = f"{user}\n\n{note}" if note else user
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
            "stream": False,
            "format": schema,
            "keep_alive": settings.ollama_keep_alive,
            "options": {
                "temperature": 0,
                "seed": SEED,
                "num_ctx": NUM_CTX,
                "num_predict": min(num_predict, _output_budget(system, user_content)),
            },
        }
        body = await _post_chat(payload)
        content = _message_content(body)
        try:
            data = json.loads(content)
            if not isinstance(data, dict):
                raise ValueError("un objet JSON est attendu")
            value = parse(data)
        except ValueError as exc:  # json.JSONDecodeError and pydantic.ValidationError included
            last_reason = _describe(exc)
            note = RETRY_NOTE_FR.format(reason=last_reason)
            if body.get("done_reason") == "length":
                num_predict = int(num_predict * 1.5)
            continue
        return ChatOutcome(
            value=value,
            model=str(body.get("model") or model),
            latency_ms=int((time.perf_counter() - started) * 1000),
            attempts=attempt,
            prompt_tokens=_int_or_none(body.get("prompt_eval_count")),
            output_tokens=_int_or_none(body.get("eval_count")),
        )
    raise AIInvalidOutputError(reason=last_reason)


# --------------------------------------------------------------------------------------------
# Status
# --------------------------------------------------------------------------------------------


def _model_installed(model: str, names: set[str]) -> bool:
    return model in names or (":" not in model and f"{model}:latest" in names)


async def status() -> AIStatusOut:
    """Reachability of Ollama (``/api/version``) and presence of the model (``/api/tags``)."""
    model = get_settings().ollama_model
    client = _get_client()
    timeout = min(_STATUS_TIMEOUT_SECONDS, _timeout_seconds())
    try:
        version_response = await client.get("/api/version", timeout=timeout)
        version_response.raise_for_status()
        tags_response = await client.get("/api/tags", timeout=timeout)
        tags_response.raise_for_status()
        version = version_response.json().get("version")
        models = tags_response.json().get("models") or []
    except (httpx2.HTTPError, ValueError, AttributeError):
        return AIStatusOut(
            ollama_reachable=False,
            model=model,
            model_available=False,
            ollama_version=None,
            message=(
                "Service d'IA local injoignable : la recherche structurée et les fonctions "
                "sans IA restent disponibles."
            ),
        )
    names = {
        str(entry[key])
        for entry in models
        if isinstance(entry, dict)
        for key in ("name", "model")
        if entry.get(key)
    }
    available = _model_installed(model, names)
    version_text = str(version) if version else None
    if available:
        message = f"Service d'IA local disponible (Ollama {version_text or '?'}, modèle {model})."
    else:
        message = (
            f"Ollama répond mais le modèle « {model} » n'est pas installé "
            f"(commande : ollama pull {model})."
        )
    return AIStatusOut(
        ollama_reachable=True,
        model=model,
        model_available=available,
        ollama_version=version_text,
        message=message,
    )
