"""Permission-filtered hybrid RAG retriever (pgvector/cosine + lexical FTS)."""

import math
import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.gateway.interfaces import ModelGatewayProtocol
from app.ai.models import DocumentChunk
from app.ai.schemas import RetrievedChunkDTO
from app.shared.enums import DataCategory

_TOKEN_RE = re.compile(r"[a-zA-Z0-9À-ÿ]+")

# Short-lived in-process retrieval cache cleared immediately on ConsentRevoked
_RAG_CONTEXT_CACHE: dict[UUID, dict[str, list[RetrievedChunkDTO]]] = {}


def invalidate_patient_rag_cache(patient_id: UUID) -> None:
    """Clear any cached RAG context for a patient when ConsentRevoked fires."""
    _RAG_CONTEXT_CACHE.pop(patient_id, None)


def clear_all_rag_caches() -> None:
    """Reset the retrieval cache (intended for isolated test runs)."""
    _RAG_CONTEXT_CACHE.clear()


def _cosine_similarity(a: list[float] | None, b: list[float] | None) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, dot / (na * nb))


def _lexical_score(query: str, text: str) -> float:
    q_tokens = {t.lower() for t in _TOKEN_RE.findall(query) if len(t) > 2}
    if not q_tokens:
        return 0.0
    t_tokens = {t.lower() for t in _TOKEN_RE.findall(text) if len(t) > 2}
    if not t_tokens:
        return 0.0
    return len(q_tokens & t_tokens) / len(q_tokens)


class PermissionFilteredRetriever:
    """Retrieves DocumentChunk rows strictly scoped by (patient_id, allowed_categories)."""

    def __init__(self, db: Session, *, gateway: ModelGatewayProtocol) -> None:
        self._db = db
        self._gateway = gateway

    def retrieve(
        self,
        *,
        patient_id: UUID,
        allowed_categories: set[DataCategory],
        query: str,
        top_k: int = 5,
        document_id: UUID | None = None,
    ) -> list[RetrievedChunkDTO]:
        """Execute permission-filtered retrieval. Never queries if allowed_categories is empty."""
        if not allowed_categories:
            return []

        allowed_values = sorted(cat.value for cat in allowed_categories)
        cache_key = (
            f"{','.join(allowed_values)}|{document_id or '*'}|{top_k}|{query.strip().lower()}"
        )
        patient_cache = _RAG_CONTEXT_CACHE.get(patient_id)
        if patient_cache and cache_key in patient_cache:
            return patient_cache[cache_key]

        # Mandatory SQL permission boundary (docs/ai/ai-safety-and-evaluation.md Rule 4)
        stmt = select(DocumentChunk).where(
            DocumentChunk.patient_id == patient_id,
            DocumentChunk.data_category.in_(allowed_values),
        )
        if document_id is not None:
            stmt = stmt.where(DocumentChunk.document_id == document_id)

        rows = self._db.execute(stmt).scalars().all()
        if not rows:
            return []

        query_vec = self._gateway.embed_texts([query])[0] if query.strip() else []
        scored: list[RetrievedChunkDTO] = []
        for row in rows:
            vec_sim = _cosine_similarity(query_vec, row.embedding)
            lex_sim = _lexical_score(query, row.content_text)
            hybrid_score = round(0.55 * lex_sim + 0.45 * vec_sim, 4)
            scored.append(
                RetrievedChunkDTO(
                    chunk_id=row.id,
                    document_id=row.document_id,
                    patient_id=row.patient_id,
                    page_number=row.page_number,
                    chunk_index=row.chunk_index,
                    section_label=row.section_label,
                    content_text=row.content_text,
                    data_category=DataCategory(row.data_category),
                    score=hybrid_score,
                )
            )

        scored.sort(key=lambda c: c.score, reverse=True)
        top = scored[:top_k]
        _RAG_CONTEXT_CACHE.setdefault(patient_id, {})[cache_key] = top
        return top
