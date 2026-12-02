"""SQLAlchemy ORM models for the `documents` schema (`ADR-004`, `ADR-006`)."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.shared.enums import DocumentType, ProcessingJobStatus, VerificationStatus
from app.shared.ids import new_uuid
from app.shared.time import utc_now


class Document(Base):
    """Uploaded medical document metadata backed by private object storage."""

    __tablename__ = "documents"
    __table_args__ = {"schema": "documents"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    document_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default=DocumentType.OTHER.value,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    uploaded_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    uploaded_by_role: Mapped[str] = mapped_column(String(32), nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    document_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")

    jobs: Mapped[list["DocumentProcessingJob"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentProcessingJob.created_at.desc()",
    )
    source_references: Mapped[list["SourceReference"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )
    extracted_facts: Mapped[list["ExtractedFact"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )


class DocumentProcessingJob(Base):
    """DB-backed async document OCR and extraction job (`ADR-006`)."""

    __tablename__ = "document_processing_jobs"
    __table_args__ = {"schema": "documents"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    document_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("documents.documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parser_version: Mapped[str] = mapped_column(String(64), nullable=False, default="v1")
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ProcessingJobStatus.QUEUED.value,
        index=True,
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    document: Mapped["Document"] = relationship(back_populates="jobs")


class SourceReference(Base):
    """Document grounding coordinates for extracted facts and RAG citations."""

    __tablename__ = "source_references"
    __table_args__ = {"schema": "documents"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    document_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("documents.documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    text_span: Mapped[str | None] = mapped_column(Text, nullable=True)
    bounding_box: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    document: Mapped["Document"] = relationship(back_populates="source_references")


class ExtractedFact(Base):
    """AI-extracted candidate clinical fact awaiting human confirmation."""

    __tablename__ = "extracted_facts"
    __table_args__ = {"schema": "documents"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    document_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("documents.documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("documents.document_processing_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_reference_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("documents.source_references.id", ondelete="SET NULL"),
        nullable=True,
    )
    fact_category: Mapped[str] = mapped_column(String(64), nullable=False)
    field_path: Mapped[str] = mapped_column(String(128), nullable=False)
    extracted_value_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    review_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=VerificationStatus.AI_EXTRACTED.value,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    document: Mapped["Document"] = relationship(back_populates="extracted_facts")
    source_reference: Mapped["SourceReference | None"] = relationship()
    reviews: Mapped[list["FactReview"]] = relationship(
        back_populates="fact",
        cascade="all, delete-orphan",
        order_by="FactReview.reviewed_at.asc()",
    )


class FactReview(Base):
    """Immutable human review audit entry preserving original AI extraction."""

    __tablename__ = "fact_reviews"
    __table_args__ = {"schema": "documents"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    fact_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("documents.extracted_facts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(32), nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    corrected_value_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    fact: Mapped["ExtractedFact"] = relationship(back_populates="reviews")
