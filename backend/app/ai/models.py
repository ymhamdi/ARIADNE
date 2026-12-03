"""SQLAlchemy 2.x ORM models for the `ai_assistant` schema.

Owned by Member 6 (`backend/app/ai/`). Stores permission-scoped document chunks,
versioned prompt templates, and auditable AI generation artifacts.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.enums import AIOutputStatus
from app.shared.ids import new_uuid
from app.shared.time import utc_now

EMBEDDING_DIMENSIONS = 64


class EmbeddingVector(TypeDecorator[list[float]]):
    """Dialect-aware embedding column: pgvector on PostgreSQL, JSON on SQLite/fallback."""

    impl = JSON
    cache_ok = True

    def __init__(self, dimensions: int = EMBEDDING_DIMENSIONS) -> None:
        super().__init__()
        self.dimensions = dimensions

    def load_dialect_impl(self, dialect: Dialect):  # type: ignore[override]
        if dialect.name == "postgresql":
            try:
                from pgvector.sqlalchemy import Vector

                return dialect.type_descriptor(Vector(self.dimensions))
            except ImportError:
                pass
        return dialect.type_descriptor(JSON())

    def process_bind_param(
        self, value: list[float] | None, dialect: Dialect
    ) -> list[float] | None:
        if value is None:
            return None
        return [float(x) for x in value]

    def process_result_value(
        self, value: Any, dialect: Dialect
    ) -> list[float] | None:
        if value is None:
            return None
        return [float(x) for x in value]


class DocumentChunk(Base):
    """Permission-tagged text chunk and embedding vector for patient-scoped RAG."""

    __tablename__ = "document_chunks"
    __table_args__ = {"schema": "ai_assistant"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    document_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    section_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(
        EmbeddingVector(EMBEDDING_DIMENSIONS),
        nullable=True,
    )
    data_category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class PromptVersion(Base):
    """Versioned prompt metadata ensuring reproducibility for every AI generation."""

    __tablename__ = "prompt_versions"
    __table_args__ = (
        UniqueConstraint("capability_name", "version_tag", name="uq_prompt_cap_version"),
        {"schema": "ai_assistant"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    capability_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_tag: Mapped[str] = mapped_column(String(32), nullable=False)
    template_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class AIGeneration(Base):
    """Persisted record of every AI output, citations, model metadata, and human review."""

    __tablename__ = "ai_generations"
    __table_args__ = {"schema": "ai_assistant"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    actor_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    capability_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    input_refs_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    output_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    citations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    ai_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=AIOutputStatus.DRAFT.value,
        index=True,
    )
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        index=True,
    )
