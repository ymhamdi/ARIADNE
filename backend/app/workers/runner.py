"""Async Document Intelligence & Embedding worker (Owned by Member 6)."""

import time

from app.ai.adapters.interfaces import DocumentVaultServiceProtocol
from app.ai.document_intelligence.pipeline import DocumentIntelligencePipeline
from app.ai.gateway.providers import get_model_gateway
from app.ai.rag.retriever import invalidate_patient_rag_cache
from app.core.config import get_settings
from app.core.db import get_session_factory
from app.core.logging import configure_logging, get_logger
from app.events.bus import EventBusProtocol, get_event_bus
from app.events.schemas import DomainEvent
from app.modules.audit.service import AuditService
from app.modules.documents.service import DocumentVaultService
from app.modules.documents.storage import ObjectStorageProtocol
from app.workers.document_vault_adapter import LiveDocumentVaultAdapter

logger = get_logger(__name__)


def register_ai_event_handlers(event_bus: EventBusProtocol) -> None:
    """Subscribe AI/RAG handlers to ConsentRevoked & FactsExtracted domain events."""

    def _on_consent_revoked(event: DomainEvent) -> None:
        if event.patient_id is not None:
            invalidate_patient_rag_cache(event.patient_id)
            logger.info(
                "Invalidated AI RAG cache after ConsentRevoked for patient=%s",
                event.patient_id,
            )

    def _on_facts_extracted(event: DomainEvent) -> None:
        logger.info(
            "Observed FactsExtracted document_id=%s fact_count=%s chunk_ready=%s",
            event.payload.get("document_id"),
            event.payload.get("fact_count"),
            event.payload.get("chunk_ready"),
        )

    event_bus.subscribe("ConsentRevoked", "ai_rag_cache_invalidator", _on_consent_revoked)
    event_bus.subscribe("FactsExtracted", "ai_rag_facts_observer", _on_facts_extracted)


def run_once(
    *,
    vault_service: DocumentVaultServiceProtocol | None = None,
    event_bus: EventBusProtocol | None = None,
    storage: ObjectStorageProtocol | None = None,
) -> bool:
    """Poll and process at most one queued DocumentProcessingJob."""
    bus = event_bus or get_event_bus()
    register_ai_event_handlers(bus)
    gateway = get_model_gateway()
    session_factory = get_session_factory()

    with session_factory() as db:
        vault = vault_service or LiveDocumentVaultAdapter(
            DocumentVaultService(
                db,
                audit_service=AuditService(db),
                event_bus=bus,
                storage=storage,
            )
        )
        pipeline = DocumentIntelligencePipeline(
            db,
            vault_service=vault,
            gateway=gateway,
            event_bus=bus,
        )
        processed = pipeline.process_next_job()
        if processed:
            db.commit()
        return processed


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    bus = get_event_bus()
    register_ai_event_handlers(bus)
    logger.info(
        "WaselCare Document Intelligence worker started (live vault). Provider=%s",
        settings.llm_provider,
    )
    while True:
        try:
            processed = run_once(event_bus=bus)
            if not processed:
                time.sleep(5)
        except KeyboardInterrupt:
            logger.info("Worker stopped cleanly.")
            break
        except Exception:  # noqa: BLE001
            logger.exception("Worker loop error; retrying after backoff.")
            time.sleep(5)


if __name__ == "__main__":
    main()
