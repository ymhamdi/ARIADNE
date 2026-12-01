# AI Orchestration — Code-Based Pipelines

WaselCare uses **deterministic Python workflow orchestration** (`backend/app/ai/orchestrator/`)—NOT unconstrained autonomous agents.

---

## 1. Standard Orchestrated Pipeline (`OrchestratorService.execute(...)`)

Every interactive AI endpoint executes this exact 6-step sequence:

```text
Step 1: Verify ActorContext & PolicyEngine.authorize(actor, patient_id, action="ai.query", categories=requested)
Step 2: Fetch permitted DTOs via module service interfaces (PatientCore, ConditionRegistry, Medication, Coordination)
        and/or retrieve permission-filtered chunks from ai_assistant.document_chunks (pgvector + FTS)
Step 3: Resolve versioned prompt template + model config from ModelRegistry
Step 4: Call ModelGateway.generate_structured(...) / generate_cited(...)
Step 5: Run Post-Generation Validators:
        - Schema validation (Pydantic)
        - Citation grounding check (every cited source_id/page must exist in fetched context!)
        - Clinical safety guardrail check (reject unauthorized dosing/prescribing/diagnostic imperatives)
Step 6: Persist AIGeneration record (ai_status="draft" or "needs_review") + emit AuditEvent; return response DTO
```

---

## 2. Condition-Aware Routing

When `patient_id` has multiple active condition cases (e.g., `cancer` + `diabetes` for Scenario A):
- The orchestrator queries `ConditionRegistryService.list_active_cases(patient_id)`.
- It checks which condition categories (`DataCategory.CANCER`, `DataCategory.DIABETES`) the requesting actor is authorized to view!
  - Example: If an oncology clinician asks for a pre-visit summary and has access to `patient_core` + `cancer` (but NOT `diabetes` unless shared), `diabetes` records are **excluded** before prompt construction.
  - If the patient (or a shared GP with access to both) requests a consultation prep summary, both condition summaries are composed cleanly while preserving condition tags and source citations.

---

## 3. Document Processing Pipeline (Async Worker)

1. `DocumentUploaded` creates a `DocumentProcessingJob(status="queued")` in Member 2's `documents` schema.
2. Worker claims the job, streams bytes via `DocumentVaultService.read_document_bytes()`, extracts text (`PyMuPDF` digital text -> OCR fallback via `Tesseract`/`PaddleOCR` if scanned page).
3. Document classifier identifies `DocumentType` (e.g., `discharge_summary`, `lab_report`).
4. Schema-constrained extractor yields candidate `ExtractedFact` payloads linked to `SourceReference(page_number, text_span)`.
5. Worker calls `DocumentVaultService.submit_extraction_results()` -> facts saved with `verification_status="ai_extracted"`, and document chunks are embedded into `ai_assistant.document_chunks` for RAG.
