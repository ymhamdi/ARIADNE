"""Create the caregivers schema table for scoped caregiver invitations.

Revision ID: 0006_caregivers
Revises: 0005_med_cancer_diabetes
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_caregivers"
down_revision: str | Sequence[str] | None = "0005_med_cancer_diabetes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "caregiver_invitations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("invited_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("invited_contact", sa.String(255), nullable=False),
        sa.Column("relationship_label", sa.String(80), nullable=True),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("requested_actions", sa.JSON(), nullable=False),
        sa.Column("requested_categories", sa.JSON(), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("accepted_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("grant_id", sa.Uuid(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="caregivers",
    )
    op.create_index(
        "ix_caregiver_invitations_patient_id",
        "caregiver_invitations",
        ["patient_id"],
        schema="caregivers",
    )
    op.create_index(
        "ix_caregiver_invitations_token_hash",
        "caregiver_invitations",
        ["token_hash"],
        unique=True,
        schema="caregivers",
    )
    op.create_index(
        "ix_caregiver_invitations_grant_id",
        "caregiver_invitations",
        ["grant_id"],
        schema="caregivers",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_caregiver_invitations_grant_id",
        table_name="caregiver_invitations",
        schema="caregivers",
    )
    op.drop_index(
        "ix_caregiver_invitations_token_hash",
        table_name="caregiver_invitations",
        schema="caregivers",
    )
    op.drop_index(
        "ix_caregiver_invitations_patient_id",
        table_name="caregiver_invitations",
        schema="caregivers",
    )
    op.drop_table("caregiver_invitations", schema="caregivers")
