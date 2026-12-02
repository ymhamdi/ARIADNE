"""Pytest fixture providing isolated in-memory SQLite sessions for AI evals."""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai import models as _ai_models  # noqa: F401
from app.ai.rag.retriever import clear_all_rag_caches
from app.core.db import Base
from app.modules.audit import service as _audit_service  # noqa: F401
from app.modules.organizations import service as _org_service  # noqa: F401
from app.security import service as _security_service  # noqa: F401

_SCHEMA_MAP = {
    "iam": None,
    "audit": None,
    "patient_core": None,
    "documents": None,
    "medication": None,
    "caregivers": None,
    "coordination": None,
    "condition_registry": None,
    "cancer": None,
    "diabetes": None,
    "ai_assistant": None,
}


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    clear_all_rag_caches()
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": _SCHEMA_MAP},
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
        clear_all_rag_caches()
