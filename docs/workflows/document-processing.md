# Workflow 2: Medical Document Upload, Extraction & Fact Confirmation

Covers **Test Workflow 2** and **Scenario B** (Hospital discharge summary -> verified structured facts + follow-up tasks).

---

## 1. Participants & Modules
- **Actors**: Patient or Authorized Clinician
- **Modules**: `documents` (M2), `workers` + `ai/document_intelligence` + `ai/rag` (M6), `patient_core` (M2), `medication` (M2), `coordination` (M4), `document-vault` UI (M3)

---

## 2. End-to-End Sequence

```mermaid
sequenceDiagram
    participant U as Patient / Clinician
    participant UI as Document Vault UI (M3)
    participant DOC as Document Vault (M2)
    participant WRK as AI Extraction Worker (M6)
    participant PC as Patient Core / Meds (M2)

    U->>UI: Upload discharge_summary.pdf
    UI->>DOC: POST /api/v1/patients/{id}/documents (multipart)
    DOC->>DOC: Validate MIME/size -> Save to private storage -> Create Document + ProcessingJob(queued)
    DOC->>PC: Emit DocumentUploaded -> Append TimelineEvent
    DOC-->>UI: 202 Accepted (document_id, job_id)

    WRK->>DOC: claim_next_queued_job() + read_document_bytes()
    WRK->>WRK: PyMuPDF / OCR -> Classify -> Schema-Constrained Extraction
    WRK->>DOC: submit_extraction_results(facts, source_references) -> status="ai_extracted"
    WRK->>WRK: Emit FactsExtracted -> Index chunks into ai_assistant.document_chunks

    U->>UI: Open document review screen (PDF side-by-side with candidate facts)
    UI->>DOC: GET /api/v1/documents/{doc_id}/extractions
    U->>UI: Confirm Allergy ("Penicillin") & Correct Dose ("Metformin 850mg")
    UI->>DOC: POST /api/v1/extractions/{fact_id}/review (decision="confirmed"|"corrected")
    DOC->>DOC: Write immutable FactReview + update review_status="patient_confirmed"
    DOC->>PC: Emit FactConfirmed -> Promote structured Allergy / MedicationStatement with provenance
```

---

## 3. Safety & Failure Rules
- Original PDF remains immutable; `GET /api/v1/documents/{document_id}/download` requires RBAC + consent check on every access.
- If OCR/LLM fails, worker calls `mark_job_failed(job_id, error_code)` and emits `DocumentProcessingFailed` -> document remains viewable manually without blocking the patient's record.
- Extracted follow-up instructions may be surfaced as suggested `CareTask` drafts for human confirmation in `coordination`.
