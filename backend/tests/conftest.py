"""Shared pytest fixtures (lead-owned — request changes in PROJECT_STATUS.md).

* Default database: a fresh in-memory SQLite per test (fast, isolated).
* ``TEST_DATABASE_URL=postgresql+psycopg://...`` runs the same suite on PostgreSQL
  (schema created once, tables truncated between tests).
* Requests made through ``client`` use their own sessions; after calling the API, use
  ``db.expire_all()`` / ``db.refresh(obj)`` before asserting on ORM objects.
* Ollama: ``OLLAMA_BASE_URL`` points to an unreachable port so no test reaches a real model by
  accident. Real-model tests are marked ``@pytest.mark.ollama`` and use ``REAL_OLLAMA_BASE_URL``.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator

from cryptography.fernet import Fernet

_TEST_STORAGE = tempfile.mkdtemp(prefix="wassel-test-storage-")
os.environ["ENVIRONMENT"] = "test"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-for-pytest-0123456789abcdef"
os.environ["DOCUMENT_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["STORAGE_DIR"] = _TEST_STORAGE
os.environ["OLLAMA_BASE_URL"] = "http://127.0.0.1:9"
os.environ["OLLAMA_TIMEOUT_SECONDS"] = "5"
os.environ["LOGIN_MAX_ATTEMPTS"] = "5"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:")

REAL_OLLAMA_BASE_URL = os.environ.get("REAL_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
IS_POSTGRES = os.environ["DATABASE_URL"].startswith("postgresql")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402,F401  (registers every table)
from app.core.config import get_settings  # noqa: E402
from app.core.taxonomy import SPECIALTIES  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import build_engine, get_db  # noqa: E402
from app.models.directory import Specialty  # noqa: E402

get_settings.cache_clear()


def seed_specialties(session: Session) -> None:
    session.add_all(
        Specialty(
            code=s.code,
            name_fr=s.name_fr,
            name_en=s.name_en,
            name_ar=s.name_ar,
            synonyms=list(s.synonyms),
        )
        for s in SPECIALTIES
    )
    session.commit()


@pytest.fixture(scope="session")
def _postgres_engine() -> Iterator[Engine | None]:
    if not IS_POSTGRES:
        yield None
        return
    eng = build_engine(os.environ["DATABASE_URL"])
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def engine(_postgres_engine: Engine | None) -> Iterator[Engine]:
    if _postgres_engine is not None:
        tables = ", ".join(t.name for t in reversed(Base.metadata.sorted_tables))
        with _postgres_engine.begin() as conn:
            conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        with Session(_postgres_engine) as session:
            seed_specialties(session)
        yield _postgres_engine
        return
    eng = build_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(eng)
    with Session(eng) as session:
        seed_specialties(session)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    with Session(engine, expire_on_commit=False, autoflush=False) as session:
        yield session


@pytest.fixture(autouse=True)
def _reset_login_limiter() -> Iterator[None]:
    """The login limiter is process-wide; every test starts with clean counters."""
    from app.services.rate_limit import reset_login_limiter

    reset_login_limiter()
    yield
    reset_login_limiter()


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    from app.main import app

    def _get_db() -> Iterator[Session]:
        with Session(engine, expire_on_commit=False, autoflush=False) as session:
            yield session

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
