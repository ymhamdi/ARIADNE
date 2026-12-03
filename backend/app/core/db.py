"""SQLAlchemy 2.x engine, session management, and declarative Base."""

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, MetaData, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Shared declarative base for all schema-isolated WaselCare modules."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Build and cache the SQLAlchemy engine."""
    settings = get_settings()
    is_sqlite = settings.database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


def get_session_factory() -> sessionmaker[Session]:
    """Return a configured sessionmaker bound to the active engine."""
    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a transactional database session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def check_database_health(db: Session) -> bool:
    """Execute a minimal DB health query."""
    db.execute(text("SELECT 1"))
    return True


SQLITE_SCHEMA_TRANSLATE_MAP: dict[str, str | None] = {
    "iam": None,
    "audit": None,
    "patient_core": None,
    "documents": None,
    "medication": None,
    "caregivers": None,
    "coordination": None,
    "condition_registry": None,
    "ai_assistant": None,
}


def create_sqlite_test_engine() -> Engine:
    """Create an in-memory SQLite test engine isolating colliding schemas via ATTACH."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": SQLITE_SCHEMA_TRANSLATE_MAP},
    )

    @event.listens_for(engine, "connect")
    def _attach_schemas(dbapi_conn: object, _record: object) -> None:
        dbapi_conn.execute("ATTACH DATABASE ':memory:' AS cancer")  # type: ignore[attr-defined]
        dbapi_conn.execute("ATTACH DATABASE ':memory:' AS diabetes")  # type: ignore[attr-defined]

    return engine
    return True
