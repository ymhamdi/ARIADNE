# AGENT_GUIDE — Document Intelligence (`document-intelligence`)

> **Primary Owners:** Member 6 (OCR/Extraction Pipeline & Worker) | Member 2 (Document Vault, Storage & Fact Review APIs)  
> **Assignments:** [member-06-ai-engineering.md](../../team/assignments/member-06-ai-engineering.md) & [member-02-patient-core.md](../../team/assignments/member-02-patient-core.md)  
> **Code Paths:** `backend/app/modules/documents/` (M2), `backend/app/ai/document_intelligence/` & `backend/app/workers/` (M6) | **DB Schema:** `documents` (M2)

---

## 1. Module Purpose
Ingest medical documents (discharge summaries, lab reports, imaging reports, prescriptions, referral letters) into private storage, extract structured candidate facts with exact page and text-span citations via asynchronous OCR/LLM pipelines, and require human confirmation before promoting extracted data into authoritative Patient Core records.

## 2. Problems It Solves
- Converts scanned and digital French/English medical PDFs into structured, searchable facts without discarding the original source document.
- Eliminates silent OCR/LLM hallucinations by treating every extraction as an `ai_extracted` candidate requiring explicit `FactReview`.
- Keeps Member 2's storage/CRUD cleanly decoupled from Member 6's PyMuPDF/OCR/LLM code (`ADR-005`).

## 3. Features and Submodules
- **Document Vault (M2 `modules/documents/`)**: Private file upload (`202 Accepted`), SHA-256 checksums, `DocumentProcessingJob` queue, `ExtractedFact` & `SourceReference` persistence, `FactReview` confirmation/correction/rejection API, authorized download streaming.
- **Extraction Pipeline (M6 `ai/document_intelligence/` + `workers/`)**: Async job claimer, PyMuPDF text parser + Tesseract/PaddleOCR fallback, document type classifier, schema-constrained LLM structured extractor, RAG chunker trigger.

## 4. What It Owns
- M2 owns `documents` schema (`documents`, `document_processing_jobs`, `source_references`, `extracted_facts`, `fact_reviews`), private storage adapter, and HTTP endpoints.
- M6 owns OCR/PDF parsing libraries, classification/extraction prompts, and worker execution loop.

## 5. What It Does NOT Own
- Direct writes to `patient_core` or `medication` tables from the AI worker (promotions happen via `FactConfirmed` event handler inside Member 2's modules!).
- Public static file URLs (forbidden).

## 6. Data Models and Relationships
- `Document(id, patient_id, document_type, title, storage_key, mime_type, byte_size, sha256_checksum, uploaded_by_user_id, uploaded_at, document_date, status)`.
- `DocumentProcessingJob(id, document_id, parser_version, status, attempts, started_at, finished_at, error_code)`.
- `SourceReference(id, document_id, page_number, section_label, text_span, bounding_box)`.
- `ExtractedFact(id, document_id, job_id, source_reference_id, fact_category, field_path, extracted_value_json, confidence, review_status)`.
- `FactReview(id, fact_id, reviewer_user_id, reviewer_role, decision, corrected_value_json, comment, reviewed_at)`.

## 7. API Endpoints and Contracts
- `POST /api/v1/patients/{patient_id}/documents` (`multipart/form-data`, returns `202 Accepted`)
- `GET /api/v1/patients/{patient_id}/documents`
- `GET /api/v1/documents/{document_id}/download`
- `GET /api/v1/documents/{document_id}/extractions`
- `POST /api/v1/extractions/{fact_id}/review`
- **Python Interface (`documents/interfaces.py`)**: `claim_next_queued_job`, `read_document_bytes`, `submit_extraction_results`, `mark_job_failed`.

## 8. Dependencies on Other Modules
- **Member 1**: `PolicyEngine`, `AuditService`, `EventBus`.
- **Member 6 <-> Member 2**: Strict `DocumentVaultServiceProtocol` boundary (`ADR-005`).

## 9. Events Produced or Consumed
- **Produces**: `DocumentUploaded` (M2), `FactsExtracted` (M6), `DocumentProcessingFailed` (M6), `FactConfirmed` (M2).

## 10. Expected Workflows and Sequence Diagrams
See [document-processing.md](../../workflows/document-processing.md).

## 11. AI Integration Points
- Schema-constrained extraction via `ModelGateway` (`mock` deterministic fixture mode or live LLM).
- Low-confidence or malformed extractions fall back to `ProcessingJobStatus.NEEDS_MANUAL_REVIEW` rather than fabricating facts.

## 12. Security and Permissions
- Max upload size enforced (`413 DOCUMENT_TOO_LARGE`); MIME/magic-byte allowlist (`PDF`, `PNG`, `JPEG` -> `415 UNSUPPORTED_MEDIA_TYPE`).
- Download endpoint enforces `PolicyEngine.authorize` and writes `AuditEvent(action="document.download")`.

## 13. Testing Requirements
- M2: upload size/MIME validation, download RBAC checks, non-destructive `FactReview` tests.
- M6: digital & scanned synthetic French/English discharge PDF extraction eval tests verifying 100% `page_number` & `text_span` provenance.

## 14. Acceptance Criteria
- Uploading a synthetic hospital discharge PDF queues extraction, yields page-cited candidate facts (`ai_extracted`), and confirms reviewed allergies/medications/follow-ups into Patient Core while preserving original extraction history.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| Vault & Worker Interface Spec | Defined (Phase 1) | `ADR-005` |
| Document Vault API (M2) | Implemented, tested | `app/modules/documents/`, migration `0004`. Upload, worker, fact review and promotion checked end to end on 2026-12-03 with a synthetic PDF that contains text. Scans were not re-tested. |
| OCR & Extraction Worker (M6) | Implemented (Mock Vault + Real PyMuPDF / Gemini Vision OCR) | `PyMuPDF` digital text, `GeminiVisionOCRProvider` + `TesseractOCRProvider` fallback, bilingual EN/FR classifier & grounded extractor, `DocumentChunkIndexer`, `workers/runner.py` |
