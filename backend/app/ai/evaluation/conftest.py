"""Pytest fixture providing isolated in-memory SQLite sessions for AI evals."""

from collections.abc import Generator

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.ai import models as _ai_models  # noqa: F401
from app.ai.rag.retriever import clear_all_rag_caches
from app.core.db import Base, create_sqlite_test_engine
from app.modules.audit import service as _audit_service  # noqa: F401
from app.modules.organizations import service as _org_service  # noqa: F401
from app.security import service as _security_service  # noqa: F401


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    clear_all_rag_caches()
    engine = create_sqlite_test_engine()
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
