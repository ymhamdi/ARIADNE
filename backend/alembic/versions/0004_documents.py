"""Create documents schema tables for Document Vault & Extraction Jobs.

Revision ID: 0004_documents
Revises: 0003_condition_registry
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_documents"
down_revision: str | Sequence[str] | None = "0003_condition_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("document_type", sa.String(64), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False, unique=True),
        sa.Column("mime_type", sa.String(128), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("sha256_checksum", sa.String(64), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("uploaded_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("document_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        schema="documents",
    )
    op.create_index("ix_documents_patient_id", "documents", ["patient_id"], schema="documents")
    op.create_index(
        "ix_documents_sha256_checksum",
        "documents",
        ["sha256_checksum"],
        schema="documents",
    )

    op.create_table(
        "document_processing_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("documents.documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("parser_version", sa.String(64), nullable=False, server_default="v1"),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="documents",
    )
    op.create_index(
        "ix_document_processing_jobs_document_id",
        "document_processing_jobs",
        ["document_id"],
        schema="documents",
    )
    op.create_index(
        "ix_document_processing_jobs_status",
        "document_processing_jobs",
        ["status"],
        schema="documents",
    )

    op.create_table(
        "source_references",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("documents.documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section_label", sa.String(128), nullable=True),
        sa.Column("text_span", sa.Text(), nullable=True),
        sa.Column("bounding_box", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="documents",
    )
    op.create_index(
        "ix_source_references_document_id",
        "source_references",
        ["document_id"],
        schema="documents",
    )

    op.create_table(
        "extracted_facts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("documents.documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id",
            sa.Uuid(),
            sa.ForeignKey("documents.document_processing_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_reference_id",
            sa.Uuid(),
            sa.ForeignKey("documents.source_references.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("fact_category", sa.String(64), nullable=False),
        sa.Column("field_path", sa.String(128), nullable=False),
        sa.Column("extracted_value_json", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("review_status", sa.String(32), nullable=False, server_default="ai_extracted"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="documents",
    )
    op.create_index(
        "ix_extracted_facts_document_id",
        "extracted_facts",
        ["document_id"],
        schema="documents",
    )
    op.create_index(
        "ix_extracted_facts_job_id",
        "extracted_facts",
        ["job_id"],
        schema="documents",
    )
    op.create_index(
        "ix_extracted_facts_review_status",
        "extracted_facts",
        ["review_status"],
        schema="documents",
    )

    op.create_table(
        "fact_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "fact_id",
            sa.Uuid(),
            sa.ForeignKey("documents.extracted_facts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("reviewer_user_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("corrected_value_json", sa.JSON(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        schema="documents",
    )
    op.create_index(
        "ix_fact_reviews_fact_id",
        "fact_reviews",
        ["fact_id"],
        schema="documents",
    )


def downgrade() -> None:
    op.drop_index("ix_fact_reviews_fact_id", table_name="fact_reviews", schema="documents")
    op.drop_table("fact_reviews", schema="documents")
    op.drop_index(
        "ix_extracted_facts_review_status",
        table_name="extracted_facts",
        schema="documents",
    )
    op.drop_index("ix_extracted_facts_job_id", table_name="extracted_facts", schema="documents")
    op.drop_index(
        "ix_extracted_facts_document_id",
        table_name="extracted_facts",
        schema="documents",
    )
    op.drop_table("extracted_facts", schema="documents")
    op.drop_index(
        "ix_source_references_document_id",
        table_name="source_references",
        schema="documents",
    )
    op.drop_table("source_references", schema="documents")
    op.drop_index(
        "ix_document_processing_jobs_status",
        table_name="document_processing_jobs",
        schema="documents",
    )
    op.drop_index(
        "ix_document_processing_jobs_document_id",
        table_name="document_processing_jobs",
        schema="documents",
    )
    op.drop_table("document_processing_jobs", schema="documents")
    op.drop_index("ix_documents_sha256_checksum", table_name="documents", schema="documents")
    op.drop_index("ix_documents_patient_id", table_name="documents", schema="documents")
    op.drop_table("documents", schema="documents")
