"""Traceability of AI calls in ``ai_interactions``.

Stored: kind, model, prompt version, status, latency, error code, the LENGTH and SHA-256 of the
text sent to the model, and the *validated* output (navigator: the criteria; summaries and
preparations: validation statistics only — the medical content itself stays in its own row).
Never stored: the raw query, document text or patient inputs, or the raw model output.
"""

from __future__ import annotations

import hashlib
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.enums import AIKind, AIStatus
from app.models.system import AIInteraction
from app.models.user import User


def fingerprint(text: str) -> tuple[int, str]:
    """(length in characters, SHA-256 hex digest) of the text sent to the model."""
    return len(text), hashlib.sha256(text.encode("utf-8")).hexdigest()


def record_interaction(
    db: Session,
    *,
    user: User,
    kind: AIKind,
    prompt_version: str,
    status: AIStatus,
    latency_ms: int | None,
    input_text: str,
    output: dict[str, Any] | None = None,
    error_code: str | None = None,
    model: str | None = None,
) -> AIInteraction:
    """Add (and flush, to get its id) one ``ai_interactions`` row; the caller commits."""
    chars, digest = fingerprint(input_text)
    row = AIInteraction(
        user_id=user.id,
        kind=kind,
        model=model or get_settings().ollama_model,
        prompt_version=prompt_version,
        status=status,
        latency_ms=latency_ms,
        input_chars=chars,
        input_sha256=digest,
        output=output,
        error_code=error_code,
    )
    db.add(row)
    db.flush()
    return row
