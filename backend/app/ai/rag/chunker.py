"""Document chunker and pgvector/SQLite chunk indexer for WaselCare RAG."""

from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.ai.gateway.interfaces import ModelGatewayProtocol
from app.ai.models import DocumentChunk
from app.ai.schemas import ParsedDocumentPage
from app.shared.enums import DataCategory


def chunk_page_text(
    text: str,
    *,
    max_chars: int = 500,
    overlap_chars: int = 80,
) -> list[str]:
    """Split page text into overlapping chunks preserving sentence/line boundaries."""
    cleaned = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + max_chars, len(cleaned))
        if end < len(cleaned):
            split_at = cleaned.rfind("\n", start, end)
            if split_at <= start + max_chars // 3:
                split_at = cleaned.rfind(" ", start, end)
            if split_at > start + max_chars // 3:
                end = split_at
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(cleaned):
            break
        start = max(end - overlap_chars, start + 1)
    return chunks


class DocumentChunkIndexer:
    """Chunks parsed document pages, computes embeddings, and persists DocumentChunk rows."""

    def __init__(self, db: Session, *, gateway: ModelGatewayProtocol) -> None:
        self._db = db
        self._gateway = gateway

    def index_document_pages(
        self,
        *,
        document_id: UUID,
        patient_id: UUID,
        pages: list[ParsedDocumentPage],
        data_category: DataCategory = DataCategory.DOCUMENTS,
        section_label: str | None = None,
    ) -> int:
        # Idempotent re-indexing per document_id
        self._db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
        )

        chunk_records: list[tuple[int, int, str]] = []
        for page in pages:
            for idx, piece in enumerate(chunk_page_text(page.text)):
                chunk_records.append((page.page_number, idx, piece))

        if not chunk_records:
            self._db.flush()
            return 0

        embeddings = self._gateway.embed_texts([rec[2] for rec in chunk_records])
        for (page_no, chunk_idx, piece), emb in zip(chunk_records, embeddings, strict=True):
            self._db.add(
                DocumentChunk(
                    document_id=document_id,
                    patient_id=patient_id,
                    page_number=page_no,
                    chunk_index=chunk_idx,
                    section_label=section_label,
                    content_text=piece,
                    embedding=emb,
                    data_category=data_category.value,
                )
            )
        self._db.flush()
        return len(chunk_records)
