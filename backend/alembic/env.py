"""Alembic environment configuration for schema-isolated WaselCare modules."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings
from app.core.db import Base

# Import module ORM metadata so Alembic tracks all integrated schemas.
from app.ai import models as ai_models  # noqa: F401
from app.modules.audit import models as audit_models  # noqa: F401
from app.modules.cancer import models as cancer_models  # noqa: F401
from app.modules.caregivers import models as caregivers_models  # noqa: F401
from app.modules.condition_registry import models as condition_registry_models  # noqa: F401
from app.modules.coordination import models as coordination_models  # noqa: F401
from app.modules.diabetes import models as diabetes_models  # noqa: F401
from app.modules.documents import models as documents_models  # noqa: F401
from app.modules.medication import models as medication_models  # noqa: F401
from app.modules.organizations import models as org_models  # noqa: F401
from app.modules.patient_core import models as patient_core_models  # noqa: F401
from app.security import models as security_models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url() -> str:
    """Resolve database URL from central application settings."""
    return get_settings().database_url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        include_schemas=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = get_url()
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
