"""Alembic migrations create exactly the ORM schema (``Base.metadata``).

* SQLite (always): ``upgrade head`` on a temporary file, then ``compare_metadata`` reports no
  difference AND a reflected snapshot (columns, types, nullability, primary keys, foreign keys with
  ON DELETE, indexes, unique and CHECK constraints) equals the one of a database built with
  ``Base.metadata.create_all``; ``downgrade base`` removes every table; the cycle is repeatable.
* PostgreSQL (``TEST_DATABASE_URL`` set): the same checks in two throw-away databases created next
  to the test database, which itself is never touched (other tests use it).
"""

from __future__ import annotations

import argparse
import os
import re
import uuid
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.pool import NullPool

from app.database.base import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")


def alembic_config(url: str) -> Config:
    """Same configuration as the CLI, with the database given as ``-x url=...``."""
    cfg = Config(str(BACKEND_DIR / "alembic.ini"), cmd_opts=argparse.Namespace(x=[f"url={url}"]))
    cfg.attributes["configure_logger"] = False  # keep pytest's logging setup intact
    return cfg


def head_revision() -> str:
    script = ScriptDirectory.from_config(alembic_config("sqlite://"))
    heads = script.get_heads()
    assert len(heads) == 1, f"migration history must stay linear, heads={heads}"
    return heads[0]


def metadata_diffs(engine: Engine) -> list[Any]:
    with engine.connect() as conn:
        context = MigrationContext.configure(
            conn,
            opts={
                "compare_type": True,
                "compare_server_default": True,
                "target_metadata": Base.metadata,
            },
        )
        return compare_metadata(context, Base.metadata)


def _sql(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def schema_snapshot(engine: Engine) -> dict[str, dict[str, Any]]:
    """Everything the database reports about the application tables, normalised for comparison."""
    insp = inspect(engine)
    dialect = engine.dialect
    snapshot: dict[str, dict[str, Any]] = {}
    for table in sorted(t for t in insp.get_table_names() if t != "alembic_version"):
        pk = insp.get_pk_constraint(table)
        snapshot[table] = {
            "columns": [
                (c["name"], c["type"].compile(dialect=dialect), c["nullable"])
                for c in insp.get_columns(table)
            ],
            "pk": (pk.get("name"), tuple(pk["constrained_columns"])),
            "fks": sorted(
                (
                    fk["name"],
                    tuple(fk["constrained_columns"]),
                    fk["referred_table"],
                    tuple(fk["referred_columns"]),
                    (fk.get("options") or {}).get("ondelete"),
                )
                for fk in insp.get_foreign_keys(table)
            ),
            "indexes": sorted(
                (ix["name"], tuple(ix["column_names"]), bool(ix["unique"]))
                for ix in insp.get_indexes(table)
            ),
            "uniques": sorted(
                (uq["name"], tuple(uq["column_names"])) for uq in insp.get_unique_constraints(table)
            ),
            "checks": sorted(
                (ck["name"], _sql(ck["sqltext"])) for ck in insp.get_check_constraints(table)
            ),
        }
    return snapshot


def _assert_migrations_match_models(url: str, reference_url: str) -> None:
    cfg = alembic_config(url)
    migrated = create_engine(url, poolclass=NullPool)
    reference = create_engine(reference_url, poolclass=NullPool)
    try:
        command.upgrade(cfg, "head")
        Base.metadata.create_all(reference)

        assert metadata_diffs(migrated) == []
        migrated_schema = schema_snapshot(migrated)
        assert len(migrated_schema) == len(Base.metadata.tables) == 17
        assert migrated_schema == schema_snapshot(reference)
        # enum columns carry their CHECK constraint, named by the naming convention
        assert "ck_users_role" in {name for name, _ in migrated_schema["users"]["checks"]}
        with migrated.connect() as conn:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert version == head_revision()

        command.downgrade(cfg, "base")
        assert set(inspect(migrated).get_table_names()) <= {"alembic_version"}
        command.upgrade(cfg, "head")  # the cycle is repeatable
        assert metadata_diffs(migrated) == []
    finally:
        migrated.dispose()
        reference.dispose()


def test_sqlite_migrations_match_models_and_downgrade(tmp_path: Path) -> None:
    _assert_migrations_match_models(
        f"sqlite:///{(tmp_path / 'migrated.db').as_posix()}",
        f"sqlite:///{(tmp_path / 'reference.db').as_posix()}",
    )


@pytest.mark.postgres
@pytest.mark.skipif(
    not TEST_DATABASE_URL.startswith("postgresql"),
    reason="needs TEST_DATABASE_URL=postgresql+psycopg://... (see docs/DATABASE.md)",
)
def test_postgresql_migrations_match_models_and_downgrade() -> None:
    base: URL = make_url(TEST_DATABASE_URL)
    suffix = uuid.uuid4().hex[:8]
    names = (f"wassel_migr_{suffix}", f"wassel_ref_{suffix}")
    admin = create_engine(
        base.set(database="postgres"), isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    try:
        with admin.connect() as conn:
            for name in names:
                conn.execute(text(f'CREATE DATABASE "{name}"'))
        migrated_url, reference_url = (
            base.set(database=name).render_as_string(hide_password=False) for name in names
        )
        _assert_migrations_match_models(migrated_url, reference_url)
    finally:
        with admin.connect() as conn:
            for name in names:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()
