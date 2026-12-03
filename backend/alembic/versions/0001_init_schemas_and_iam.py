"""Create isolated module schemas, pgvector extension, and Phase 2 IAM/Org/Audit tables.

Revision ID: 0001_init_schemas_and_iam
Revises: None
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_init_schemas_and_iam"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MODULE_SCHEMAS = (
    "iam",
    "audit",
    "patient_core",
    "documents",
    "medication",
    "caregivers",
    "coordination",
    "condition_registry",
    "cancer",
    "diabetes",
    "ai_assistant",
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    for schema_name in MODULE_SCHEMAS:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema_name}")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=True, unique=True),
        sa.Column("phone", sa.String(32), nullable=True, unique=True),
        sa.Column("password_hash", sa.String(512), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("account_status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("memberships_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="iam",
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("iam.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="iam",
    )

    op.create_table(
        "organizations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("org_type", sa.String(32), nullable=False),
        sa.Column("license_ref", sa.String(100), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="iam",
    )

    op.create_table(
        "organization_memberships",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("iam.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("iam.organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "organization_id", "role", name="uq_org_membership_role"),
        schema="iam",
    )

    op.create_table(
        "care_team_memberships",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("clinician_user_id", sa.Uuid(), sa.ForeignKey("iam.users.id"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("iam.organizations.id"), nullable=False),
        sa.Column("relationship_role", sa.String(64), nullable=False),
        sa.Column("allowed_categories", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        schema="iam",
    )

    op.create_table(
        "patient_access_grants",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("grantee_user_id", sa.Uuid(), sa.ForeignKey("iam.users.id"), nullable=True),
        sa.Column("grantee_org_id", sa.Uuid(), sa.ForeignKey("iam.organizations.id"), nullable=True),
        sa.Column("grant_type", sa.String(40), nullable=False),
        sa.Column("permitted_actions", sa.JSON(), nullable=False),
        sa.Column("data_categories", sa.JSON(), nullable=False),
        sa.Column("purpose", sa.String(40), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        schema="iam",
    )

    op.create_table(
        "consent_records",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("grant_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("scope_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="iam",
    )

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True, index=True),
        sa.Column("actor_role", sa.String(32), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("patient_id", sa.Uuid(), nullable=True, index=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("purpose", sa.String(40), nullable=True),
        sa.Column("outcome", sa.String(20), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, index=True),
        schema="audit",
    )


def downgrade() -> None:
    op.drop_table("audit_events", schema="audit")
    op.drop_table("consent_records", schema="iam")
    op.drop_table("patient_access_grants", schema="iam")
    op.drop_table("care_team_memberships", schema="iam")
    op.drop_table("organization_memberships", schema="iam")
    op.drop_table("organizations", schema="iam")
    op.drop_table("refresh_tokens", schema="iam")
    op.drop_table("users", schema="iam")
    for schema_name in reversed(MODULE_SCHEMAS):
        op.execute(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE")
