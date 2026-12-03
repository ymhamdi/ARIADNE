# ADR-005: Document Vault vs AI Extraction Boundary & Canonical Enums

- **Status**: Accepted
- **Owner**: Member 2 (Patient Core Backend) & Member 6 (AI Engineering)
- **Date**: 2026-12-01

## Context

In the original architecture doc:
- Section 4.3 bundles file storage, OCR, LLM extraction, and human confirmation inside one "Document Intelligence module".
- Team assignments allocate "documents" to **Member 2** and "document intelligence" to **Member 6**.
- Sections 4.3, 4.6, and 5.2 use three inconsistent status vocabularies (`extracted/patient_confirmed/clinician_verified/rejected` vs `draft/needs_review/approved/rejected` vs `self-reported/extracted/confirmed/clinician-verified`).

## Decision

1. **Clean Split Between Storage/Confirmation and AI Extraction**:
   - **Member 2 owns `backend/app/modules/documents/` (Document Vault & Review)**: file upload validation, private storage adapter, `Document`, `DocumentProcessingJob`, `ExtractedFact`, `FactReview`, `SourceReference` persistence, authorized file streaming, and human confirmation/rejection APIs.
   - **Member 6 owns `backend/app/ai/document_intelligence/` & `backend/app/workers/`**: consumes `DocumentUploaded` / polls `DocumentProcessingJob`, reads PDF bytes via Member 2's `DocumentVaultService.read_document_bytes()`, performs PyMuPDF text extraction + OCR + LLM schema-constrained extraction, and persists candidate facts via `DocumentVaultService.submit_extraction_results()`.
2. **Canonical Status Enums** (defined in `backend/app/shared/enums.py` & `docs/contracts/shared-schemas.md`):
   - `VerificationStatus`: `self_reported`, `ai_extracted`, `patient_confirmed`, `clinician_verified`, `rejected`
   - `AIOutputStatus`: `draft`, `needs_review`, `approved`, `rejected`
   - `ProcessingJobStatus`: `queued`, `processing`, `completed`, `failed`, `needs_manual_review`
3. **Non-Destructive Corrections**: Confirming or editing an `ExtractedFact` writes an immutable `FactReview` record preserving the original `extracted_value` alongside `corrected_value` and `reviewer_id`.

## Consequences

- **Positive**: Member 2 and Member 6 never touch each other's files and communicate over one typed Python interface.
