"""FastAPI application factory.

Run locally:  ``.venv\\Scripts\\python -m uvicorn app.main:app --reload --port 8000``
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers

logger = logging.getLogger("wassel")

_DOCS_PATHS = ("/api/docs", "/api/openapi.json")
_LOCAL_OLLAMA_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal", "ollama"}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    if settings.uses_insecure_jwt_secret:
        logger.warning("JWT_SECRET_KEY is the insecure default: run scripts/bootstrap_env.py")
    if not settings.document_encryption_key:
        logger.warning("DOCUMENT_ENCRYPTION_KEY is missing: document uploads are disabled")
    ollama_host = urlsplit(settings.ollama_base_url).hostname or ""
    if ollama_host not in _LOCAL_OLLAMA_HOSTS:
        logger.warning(
            "OLLAMA_BASE_URL points to %s: medical text would leave this machine "
            "(Organic Law 2004-63 art. 52 requires authorisation for transfers abroad)",
            ollama_host,
        )
    if settings.environment == "production" and any(
        "localhost" in origin or "127.0.0.1" in origin for origin in settings.cors_origins
    ):
        logger.warning("CORS_ORIGINS still allows localhost in production: set the real origin")
    yield
    # The AI package keeps one shared HTTP client to Ollama; close it on shutdown.
    try:
        from app.ai.client import aclose_shared_client
    except ImportError:  # pragma: no cover - AI package not installed yet
        return
    await aclose_shared_client()


async def security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    path = request.url.path
    if path.startswith("/api") and not path.startswith(_DOCS_PATHS):
        # Medical data must never be cached by browsers or proxies.
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault(
            "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
        )
    return response


def create_app() -> FastAPI:
    settings = get_settings()
    docs_enabled = settings.environment != "production"  # no public API explorer in production
    app = FastAPI(
        title="WASSEL CARE API",
        version=settings.version,
        summary="Healthcare access & care-coordination platform (HackNHeal 2026 prototype)",
        description=(
            "Prototype de navigation et de coordination des soins. Ne pose pas de diagnostic, "
            "ne fait pas de triage, ne prescrit pas. Données synthétiques uniquement."
        ),
        docs_url="/api/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs_enabled else None,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition", "Retry-After"],
    )
    app.middleware("http")(security_headers)
    register_exception_handlers(app)
    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
