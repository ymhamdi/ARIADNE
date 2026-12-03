"""Create condition_registry.condition_cases table.

Revision ID: 0003_condition_registry
Revises: 0002_phase3_core_coord_ai
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_condition_registry"
down_revision: str | Sequence[str] | None = "0002_phase3_core_coord_ai"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "condition_cases",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("module_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("lead_clinician_id", sa.Uuid(), nullable=True),
        sa.Column("lead_org_id", sa.Uuid(), nullable=True),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="condition_registry",
    )
    op.create_index(
        "ix_condition_cases_patient_id",
        "condition_cases",
        ["patient_id"],
        schema="condition_registry",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_condition_cases_patient_id",
        table_name="condition_cases",
        schema="condition_registry",
    )
    op.drop_table("condition_cases", schema="condition_registry")
