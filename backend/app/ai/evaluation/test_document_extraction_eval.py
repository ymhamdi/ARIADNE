"""Document Intelligence evaluation tests (digital EN/FR PDFs, OCR fallback, provenance)."""

from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.adapters.mock_services import MockDocumentVaultService
from app.ai.document_intelligence.pipeline import DocumentIntelligencePipeline
from app.ai.evaluation.synthetic_fixtures import (
    SYNTHETIC_EN_DISCHARGE_PAGES,
    SYNTHETIC_FR_DISCHARGE_PAGES,
    SYNTHETIC_LAB_REPORT_PAGES,
    build_pdf_bytes,
    build_scanned_blank_pdf_bytes,
)
from app.ai.gateway.providers import MockModelGateway
from app.ai.models import DocumentChunk
from app.ai.rag.retriever import clear_all_rag_caches
from app.events.bus import InProcessEventBus
from app.events.schemas import DomainEvent
from app.shared.enums import DataCategory, DocumentType, ProcessingJobStatus, VerificationStatus


class _MockOCRProvider:
    @property
    def method_name(self) -> str:
        return "ocr_mock"

    def extract_text_from_image(self, image_bytes: bytes, *, language_hint: str = "eng+fra") -> str:
        return (
            "Discharge Summary\n"
            "Allergies: Latex\n"
            "Metformin 500 mg once daily\n"
            "Follow-up: Cardiology review in 2 weeks"
        )


def test_digital_english_discharge_pdf_extraction_and_provenance(db_session: Session) -> None:
    clear_all_rag_caches()
    patient_id = uuid4()
    vault = MockDocumentVaultService()
    bus = InProcessEventBus()
    emitted: list[DomainEvent] = []
    bus.subscribe("FactsExtracted", "eval_listener", emitted.append)

    pdf_bytes = build_pdf_bytes(SYNTHETIC_EN_DISCHARGE_PAGES)
    job = vault.enqueue_synthetic_document(
        patient_id=patient_id,
        title="Discharge Summary EN",
        content_bytes=pdf_bytes,
        data_category=DataCategory.DOCUMENTS,
    )

    pipeline = DocumentIntelligencePipeline(
        db_session,
        vault_service=vault,
        gateway=MockModelGateway(),
        event_bus=bus,
    )
    assert pipeline.process_next_job() is True
    assert vault.get_job_status(job.job_id) == ProcessingJobStatus.COMPLETED

    extraction = vault.submitted_extractions[job.document_id]
    assert extraction.document_type == DocumentType.DISCHARGE_SUMMARY
    assert len(extraction.facts) >= 4
    categories = {f.fact_category for f in extraction.facts}
    assert {"allergy", "medication", "condition", "follow_up"}.issubset(categories)

    for fact in extraction.facts:
        assert fact.verification_status == VerificationStatus.AI_EXTRACTED
        assert 1 <= fact.page_number <= len(SYNTHETIC_EN_DISCHARGE_PAGES)
        assert fact.text_span in SYNTHETIC_EN_DISCHARGE_PAGES[fact.page_number - 1]

    chunks = db_session.execute(
        select(DocumentChunk).where(DocumentChunk.document_id == job.document_id)
    ).scalars().all()
    assert len(chunks) >= 2
    assert all(c.patient_id == patient_id for c in chunks)
    assert len(emitted) == 1
    assert emitted[0].payload["chunk_ready"] is True


def test_digital_french_discharge_and_lab_report_extraction(db_session: Session) -> None:
    clear_all_rag_caches()
    patient_id = uuid4()
    vault = MockDocumentVaultService()
    bus = InProcessEventBus()

    fr_job = vault.enqueue_synthetic_document(
        patient_id=patient_id,
        title="Compte Rendu FR",
        content_bytes=build_pdf_bytes(SYNTHETIC_FR_DISCHARGE_PAGES),
    )
    lab_job = vault.enqueue_synthetic_document(
        patient_id=patient_id,
        title="Bilan Glycemie",
        content_bytes=build_pdf_bytes(SYNTHETIC_LAB_REPORT_PAGES),
        data_category=DataCategory.DIABETES,
    )

    pipeline = DocumentIntelligencePipeline(
        db_session,
        vault_service=vault,
        gateway=MockModelGateway(),
        event_bus=bus,
    )
    assert pipeline.process_next_job() is True
    assert pipeline.process_next_job() is True
    assert pipeline.process_next_job() is False

    fr_out = vault.submitted_extractions[fr_job.document_id]
    assert fr_out.document_type == DocumentType.DISCHARGE_SUMMARY
    assert any(f.fact_category == "medication" for f in fr_out.facts)
    assert any(f.fact_category == "follow_up" for f in fr_out.facts)
    assert all(f.verification_status == VerificationStatus.AI_EXTRACTED for f in fr_out.facts)

    lab_out = vault.submitted_extractions[lab_job.document_id]
    assert lab_out.document_type == DocumentType.LAB_REPORT
    obs_facts = [f for f in lab_out.facts if f.fact_category == "observation"]
    assert len(obs_facts) >= 2


def test_scanned_pdf_ocr_fallback_and_empty_manual_review(db_session: Session) -> None:
    clear_all_rag_caches()
    patient_id = uuid4()
    vault = MockDocumentVaultService()
    bus = InProcessEventBus()
    scanned_pdf = build_scanned_blank_pdf_bytes()

    job_ocr = vault.enqueue_synthetic_document(
        patient_id=patient_id,
        title="Scanned Discharge",
        content_bytes=scanned_pdf,
    )
    ocr_pipeline = DocumentIntelligencePipeline(
        db_session,
        vault_service=vault,
        gateway=MockModelGateway(),
        event_bus=bus,
        ocr_provider=_MockOCRProvider(),
    )
    assert ocr_pipeline.process_next_job() is True
    assert vault.get_job_status(job_ocr.job_id) == ProcessingJobStatus.COMPLETED
    assert len(vault.submitted_extractions[job_ocr.document_id].facts) >= 3

    job_empty = vault.enqueue_synthetic_document(
        patient_id=patient_id,
        title="Unreadable Scan",
        content_bytes=scanned_pdf,
    )
    no_ocr_pipeline = DocumentIntelligencePipeline(
        db_session,
        vault_service=vault,
        gateway=MockModelGateway(),
        event_bus=bus,
    )
    assert no_ocr_pipeline.process_next_job() is True
    assert vault.get_job_status(job_empty.job_id) == ProcessingJobStatus.NEEDS_MANUAL_REVIEW
    empty_out = vault.submitted_extractions[job_empty.document_id]
    assert empty_out.needs_manual_review is True
    assert empty_out.facts == []


def test_worker_run_once_with_session_factory(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from contextlib import contextmanager

    from app.workers import runner

    patient_id = uuid4()
    vault = MockDocumentVaultService()
    bus = InProcessEventBus()
    vault.enqueue_synthetic_document(
        patient_id=patient_id,
        title="Worker Lab PDF",
        content_bytes=build_pdf_bytes(SYNTHETIC_LAB_REPORT_PAGES),
        data_category=DataCategory.DIABETES,
    )

    @contextmanager
    def _session_ctx():
        yield db_session

    monkeypatch.setattr(runner, "get_session_factory", lambda: _session_ctx)
    assert runner.run_once(vault_service=vault, event_bus=bus) is True
    assert runner.run_once(vault_service=vault, event_bus=bus) is False


def test_llm_extraction_fallback_verifies_spans_and_rejects_hallucinations(
    db_session: Session,
) -> None:
    from typing import Any

    from app.ai.document_intelligence.extractor import extract_facts_from_pages
    from app.ai.gateway.interfaces import GatewayGenerationResult
    from app.ai.schemas import ParsedDocumentPage

    class _FakeLLMExtractGateway(MockModelGateway):
        def generate_structured(
            self,
            *,
            capability_name: str,
            system_prompt: str,
            user_prompt: str,
            permitted_context: dict[str, Any],
            output_schema_name: str,
        ) -> GatewayGenerationResult:
            return GatewayGenerationResult(
                content={
                    "facts": [
                        {
                            "fact_category": "allergy",
                            "field_path": "allergies[].substance",
                            "extracted_value": {"substance": "Ibuprofen"},
                            "confidence": 0.91,
                            "page_number": 1,
                            "section_label": "Narrative",
                            "text_span": "patient reported hives after taking Ibuprofen last year",
                        },
                        {
                            "fact_category": "medication",
                            "field_path": "medications[]",
                            "extracted_value": {"drug_name": "FakeDrug", "dose_text": "999 mg"},
                            "confidence": 0.95,
                            "page_number": 1,
                            "section_label": "Narrative",
                            "text_span": "this quote does not exist anywhere in the document",
                        },
                    ]
                },
                provider="mock",
                model_name="fake-llm-extract",
            )

    unstructured_pages = [
        ParsedDocumentPage(
            page_number=1,
            text=(
                "During clinic intake, the patient reported hives after taking Ibuprofen "
                "last year and asked to review options at the next visit."
            ),
            extraction_method="pymupdf_text",
            char_count=128,
        )
    ]
    out = extract_facts_from_pages(
        document_id=uuid4(),
        pages=unstructured_pages,
        gateway=_FakeLLMExtractGateway(),
    )
    assert len(out.facts) == 1
    assert out.facts[0].fact_category == "allergy"
    assert out.facts[0].extracted_value["substance"] == "Ibuprofen"
    assert out.facts[0].verification_status == VerificationStatus.AI_EXTRACTED


def test_gemini_vision_ocr_provider_image_and_missing_key_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.ai.document_intelligence.pdf_parser import (
        GeminiVisionOCRProvider,
        MedicalDocumentParser,
        get_default_ocr_provider,
    )

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    vision = GeminiVisionOCRProvider(api_key="")
    assert vision.method_name == "ocr_gemini_vision"
    assert vision.extract_text_from_image(b"fake-png", mime_type="image/png") == ""

    # Unkeyed image falls back cleanly to image_empty without crashing
    pages = MedicalDocumentParser(ocr_provider=vision).parse(
        b"fake-jpg", mime_type="image/jpeg"
    )
    assert len(pages) == 1
    assert pages[0].extraction_method == "image_empty"

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-test-key")
    selected = get_default_ocr_provider(llm_provider_hint="gemini")
    assert selected.method_name == "ocr_gemini_vision"


