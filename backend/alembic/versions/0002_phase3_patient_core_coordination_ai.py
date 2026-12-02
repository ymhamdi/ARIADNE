"""Create Phase 3/4 tables for patient_core, coordination, and ai_assistant schemas.

Revision ID: 0002_phase3_patient_core_coordination_ai
Revises: 0001_init_schemas_and_iam
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.ai.models import EMBEDDING_DIMENSIONS, EmbeddingVector

revision: str = "0002_phase3_patient_core_coordination_ai"
down_revision: str | Sequence[str] | None = "0001_init_schemas_and_iam"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- patient_core schema (Member 2) ---
    op.create_table(
        "patients",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=True, unique=True),
        sa.Column("claim_code_hash", sa.String(128), nullable=True, unique=True),
        sa.Column("claim_code_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("profile_status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_org_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="patient_core",
    )
    op.create_index("ix_patients_user_id", "patients", ["user_id"], schema="patient_core")
    op.create_index(
        "ix_patients_claim_code_hash", "patients", ["claim_code_hash"], schema="patient_core"
    )

    op.create_table(
        "patient_profiles",
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("first_name", sa.String(100), nullable=False),
        sa.Column("last_name", sa.String(100), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        sa.Column("sex_at_birth", sa.String(32), nullable=True),
        sa.Column("blood_type", sa.String(16), nullable=True),
        sa.Column("preferred_language", sa.String(16), nullable=True),
        sa.Column("emergency_contact_name", sa.String(120), nullable=True),
        sa.Column("emergency_contact_phone", sa.String(32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="patient_core",
    )

    op.create_table(
        "patient_identifiers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("system", sa.String(100), nullable=False),
        sa.Column("value", sa.String(120), nullable=False),
        sa.Column("issuer_org_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("patient_id", "system", "value", name="uq_patient_identifier"),
        schema="patient_core",
    )
    op.create_index(
        "ix_patient_identifiers_patient_id",
        "patient_identifiers",
        ["patient_id"],
        schema="patient_core",
    )

    op.create_table(
        "allergies",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("substance", sa.String(200), nullable=False),
        sa.Column("reaction", sa.String(300), nullable=True),
        sa.Column("severity", sa.String(32), nullable=False, server_default="moderate"),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("source_fact_id", sa.Uuid(), nullable=True, unique=True),
        sa.Column("source_reference_json", sa.JSON(), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("data_category", sa.String(32), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="patient_core",
    )
    op.create_index("ix_allergies_patient_id", "allergies", ["patient_id"], schema="patient_core")

    op.create_table(
        "clinical_conditions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("icd_or_code", sa.String(64), nullable=True),
        sa.Column("clinical_status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("onset_date", sa.Date(), nullable=True),
        sa.Column("linked_condition_case_id", sa.Uuid(), nullable=True),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("source_fact_id", sa.Uuid(), nullable=True, unique=True),
        sa.Column("source_reference_json", sa.JSON(), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("data_category", sa.String(32), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="patient_core",
    )
    op.create_index(
        "ix_clinical_conditions_patient_id",
        "clinical_conditions",
        ["patient_id"],
        schema="patient_core",
    )

    op.create_table(
        "observations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(80), nullable=False),
        sa.Column("label", sa.String(200), nullable=False),
        sa.Column("value_numeric", sa.Float(), nullable=True),
        sa.Column("value_text", sa.String(500), nullable=True),
        sa.Column("unit", sa.String(40), nullable=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=True),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("source_fact_id", sa.Uuid(), nullable=True, unique=True),
        sa.Column("source_reference_json", sa.JSON(), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("data_category", sa.String(32), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="patient_core",
    )
    op.create_index(
        "ix_observations_patient_id", "observations", ["patient_id"], schema="patient_core"
    )

    op.create_table(
        "encounters",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("clinician_user_id", sa.Uuid(), nullable=False),
        sa.Column("encounter_type", sa.String(40), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="patient_core",
    )
    op.create_index(
        "ix_encounters_patient_id", "encounters", ["patient_id"], schema="patient_core"
    )

    op.create_table(
        "clinical_notes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "encounter_id",
            sa.Uuid(),
            sa.ForeignKey("patient_core.encounters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("author_user_id", sa.Uuid(), nullable=False),
        sa.Column("author_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("note_type", sa.String(40), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("signature_status", sa.String(32), nullable=False),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("parent_note_id", sa.Uuid(), nullable=True),
        sa.Column("ai_generation_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="patient_core",
    )

    op.create_table(
        "timeline_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Uuid(),
            sa.ForeignKey("patient_core.patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("summary_snippet", sa.String(500), nullable=True),
        sa.Column("source_module", sa.String(64), nullable=False),
        sa.Column("source_type", sa.String(64), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("condition_case_id", sa.Uuid(), nullable=True),
        sa.Column("data_category", sa.String(32), nullable=False),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "patient_id",
            "source_module",
            "source_type",
            "source_id",
            "event_type",
            name="uq_timeline_source_event",
        ),
        schema="patient_core",
    )
    op.create_index(
        "ix_timeline_events_patient_id",
        "timeline_events",
        ["patient_id"],
        schema="patient_core",
    )

    # --- coordination schema (Member 4) ---
    op.create_table(
        "care_plans",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("condition_case_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("goal_summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("review_date", sa.Date(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="coordination",
    )
    op.create_index("ix_care_plans_patient_id", "care_plans", ["patient_id"], schema="coordination")

    op.create_table(
        "care_tasks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column(
            "care_plan_id",
            sa.Uuid(),
            sa.ForeignKey("coordination.care_plans.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("condition_case_id", sa.Uuid(), nullable=True),
        sa.Column("task_type", sa.String(40), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assigned_to_user_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("status_note", sa.String(500), nullable=True),
        sa.Column("status_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status_changed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_module", sa.String(32), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_module", "source_id", name="uq_care_tasks_source"),
        schema="coordination",
    )
    op.create_index(
        "ix_care_tasks_patient_status", "care_tasks", ["patient_id", "status"], schema="coordination"
    )

    op.create_table(
        "appointments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("clinician_user_id", sa.Uuid(), nullable=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("location", sa.String(200), nullable=True),
        sa.Column("reason", sa.String(300), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="coordination",
    )
    op.create_index(
        "ix_appointments_patient_id", "appointments", ["patient_id"], schema="coordination"
    )

    op.create_table(
        "referrals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("referring_clinician_id", sa.Uuid(), nullable=False),
        sa.Column("target_specialty", sa.String(100), nullable=False),
        sa.Column("destination_org_id", sa.Uuid(), nullable=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("follow_up_task_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="coordination",
    )
    op.create_index("ix_referrals_patient_id", "referrals", ["patient_id"], schema="coordination")

    op.create_table(
        "test_order_references",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("test_name", sa.String(200), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("result_document_id", sa.Uuid(), nullable=True),
        sa.Column("care_task_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="coordination",
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("recipient_user_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(16), nullable=False),
        sa.Column("template_key", sa.String(64), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivery_status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="coordination",
    )
    op.create_index(
        "ix_notifications_recipient", "notifications", ["recipient_user_id"], schema="coordination"
    )

    # --- ai_assistant schema (Member 6) ---
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("section_label", sa.String(120), nullable=True),
        sa.Column("content_text", sa.Text(), nullable=False),
        sa.Column("embedding", EmbeddingVector(EMBEDDING_DIMENSIONS), nullable=True),
        sa.Column("data_category", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="ai_assistant",
    )
    op.create_index(
        "ix_document_chunks_patient_cat",
        "document_chunks",
        ["patient_id", "data_category"],
        schema="ai_assistant",
    )

    op.create_table(
        "prompt_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("capability_name", sa.String(64), nullable=False),
        sa.Column("version_tag", sa.String(32), nullable=False),
        sa.Column("template_hash", sa.String(64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("capability_name", "version_tag", name="uq_prompt_cap_version"),
        schema="ai_assistant",
    )

    op.create_table(
        "ai_generations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("capability_name", sa.String(64), nullable=False),
        sa.Column("model_provider", sa.String(32), nullable=False),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(32), nullable=False),
        sa.Column("input_refs_json", sa.JSON(), nullable=False),
        sa.Column("output_json", sa.JSON(), nullable=False),
        sa.Column("citations_json", sa.JSON(), nullable=False),
        sa.Column("ai_status", sa.String(32), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="ai_assistant",
    )


def downgrade() -> None:
    op.drop_table("ai_generations", schema="ai_assistant")
    op.drop_table("prompt_versions", schema="ai_assistant")
    op.drop_table("document_chunks", schema="ai_assistant")
    op.drop_table("notifications", schema="coordination")
    op.drop_table("test_order_references", schema="coordination")
    op.drop_table("referrals", schema="coordination")
    op.drop_table("appointments", schema="coordination")
    op.drop_table("care_tasks", schema="coordination")
    op.drop_table("care_plans", schema="coordination")
    op.drop_table("timeline_events", schema="patient_core")
    op.drop_table("clinical_notes", schema="patient_core")
    op.drop_table("encounters", schema="patient_core")
    op.drop_table("observations", schema="patient_core")
    op.drop_table("clinical_conditions", schema="patient_core")
    op.drop_table("allergies", schema="patient_core")
    op.drop_table("patient_identifiers", schema="patient_core")
    op.drop_table("patient_profiles", schema="patient_core")
    op.drop_table("patients", schema="patient_core")
