# Assignment: Member 6 — AI Engineering

---

## 1. Developer Mission
Build WaselCare's shared AI infrastructure, code-based workflow orchestrator, asynchronous Document Intelligence extraction pipeline, permission-filtered `pgvector` RAG system, non-autonomous care coordination & summarization assistants, and safety evaluation suite—ensuring every AI output is grounded, permission-enforced, traceable, and explicitly marked as a draft.

---

## 2. Exact Scope
- **Shared AI Infrastructure (`backend/app/ai/gateway/`, `registry/`, `evaluation/`)**:
  - `ModelGatewayProtocol` supporting `mock` (offline deterministic), plus configurable `gemini` / `openai` / `ollama` providers.
  - Versioned prompt registry (`PromptVersion`), generation tracking (`AIGeneration`), and synthetic evaluation harness.
- **Code-Based Orchestrator (`backend/app/ai/orchestrator/`)**:
  - Deterministic Python workflows calling `PolicyEngine.get_allowed_categories(...)` *before* retrieving data, enforcing citation verification and clinical safety filters *before* returning outputs.
- **Document Intelligence & Worker (`backend/app/ai/document_intelligence/`, `backend/app/workers/`)**:
  - Async worker polling `documents.document_processing_jobs`, extracting text via `PyMuPDF` + OCR (`Tesseract`/`PaddleOCR`), classifying documents, extracting schema-constrained candidate `ExtractedFact` payloads with exact `page_number` & `text_span` citations, and generating document chunks for `pgvector`.
- **RAG & Capabilities (`backend/app/ai/rag/`, `capabilities/`)**:
  - Permission-filtered `pgvector` + FTS RAG Q&A, plain-language explanation, consultation preparation draft, clinical handover draft, and non-diagnostic missing-followup/medication-conflict flags.
- **Frontend Widgets (`frontend/src/features/ai-assistant/`)**:
  - Cited Patient Q&A panel, Draft Handover/Summary approval card (prominently displaying `AI DRAFT — REQUIRES HUMAN REVIEW` + citations), Consultation Prep card.
- **Out of scope**: Document file upload/storage/human review endpoints (Member 2 owns `documents/`), Patient/Doctor full page routing (Members 3–4), clinical decisioning/diagnosis/prescribing (strictly prohibited).

---

## 3. Owned Files and Directories
- **Backend**:
  - `backend/app/ai/*` (`gateway/`, `registry/`, `orchestrator/`, `document_intelligence/`, `rag/`, `capabilities/`, `evaluation/`)
  - `backend/app/workers/*`
- **Frontend**:
  - `frontend/src/features/ai-assistant/*`
  - `frontend/tests/ai/*`
- **Docs**:
  - `docs/ai/*`
  - `docs/modules/document-intelligence/AGENT_GUIDE.md`
  - `docs/modules/ai-assistant/AGENT_GUIDE.md`

---

## 4. Modules Responsible For
- `ai` (`ai_assistant` schema: `document_chunks`, `ai_generations`, `prompt_versions`)
- `workers` (Async Document Intelligence & Embedding worker)
- `document-intelligence` (OCR/Extraction pipeline half; coordinates with Member 2's Document Vault)
- `ai-assistant` (Orchestrator, RAG, Summaries, Frontend AI slots)

---

## 5. Dependencies on Teammates
- **Depends on Member 1**: `PolicyEngine.get_allowed_categories(...)`, `ConditionRegistryService`, `AuditService`, `EventBus`, `pgvector` DB config, frontend UI kit.
- **Depends on Member 2**: `DocumentVaultService` (`claim_next_queued_job`, `read_document_bytes`, `submit_extraction_results`, `mark_job_failed`), `PatientCoreService`, `MedicationService`. *(Develop against mocked `DocumentVaultService` + local synthetic PDFs until Member 2 merges.)*
- **Depends on Member 4**: `CoordinationService` (open tasks/appointments for consultation prep & gap flags).
- **Depends on Member 5**: `CancerService` (permission-filtered oncology context).
- **Depends on Member 7**: `DiabetesService` (permission-filtered diabetes context).
- **Consumed by Members 3 & 4**: Embed `<AIAssistantSlot />` and `<HandoverDraftCard />` inside Patient & Doctor workspaces.

---

## 6. Interfaces You Must Implement
1. `AIOrchestratorProtocol` (`app/ai/orchestrator/interfaces.py`):
   - `answer_patient_question(...) -> CitedQAResponseDTO`
   - `explain_plain_language(...) -> AIExplanationDTO`
   - `generate_consultation_prep(...) -> AIGenerationDTO`
   - `generate_handover_draft(...) -> AIGenerationDTO`
   - `review_ai_output(generation_id, decision, actor) -> AIGenerationDTO`
   - `detect_coordination_flags(patient_id, actor) -> list[CoordinationFlagDTO]`
2. `ModelGatewayProtocol` (`app/ai/gateway/interfaces.py`) with `mock` + live provider support.
3. **Frontend Exports (`features/ai-assistant/index.ts`)**:
   - `<PatientQAPanel />`, `<HandoverDraftPanel />`, `<ConsultationPrepCard />`, `<AIStatusBadge />`.

---

## 7. Forbidden Changes Without Agreement
- Do NOT write directly to `documents.documents`, `documents.extracted_facts`, or `patient_core.*` SQL tables—always call Member 2's service interfaces!
- Do NOT disable permission pre-filtering or pass unpermitted condition data into LLM prompts.
- Do NOT let any capability output prescriptive clinical orders ("take X mg", "stop chemotherapy", "diagnosed with...") without validator rejection.

---

## 8. Suggested Implementation Order
1. Implement `ai/gateway/` (`mock` deterministic provider + configured real LLM/embedding adapter) and `ai/registry/` prompt templates + `ai_generations` logging.
2. Implement `ai/document_intelligence/` (PyMuPDF text extraction, OCR fallback, schema-constrained JSON fact extractor with `page_number` & `text_span` traceability) + `workers/runner.py`.
3. Implement `ai/rag/` (`document_chunks` pgvector + FTS hybrid retriever with mandatory `WHERE patient_id = :pid AND data_category = ANY(:allowed)`).
4. Implement `ai/orchestrator/` + `ai/capabilities/` (`patient_qa`, `plain_explain`, `consult_prep`, `handover_draft`, `coord_flags`) + deterministic safety/citation validators.
5. Build `ai/evaluation/` golden test suite & `frontend/src/features/ai-assistant/` components.

---

## 9. Tests You Must Provide
- **Document Extraction Eval**: synthetic digital + scanned French/English PDFs verifying `page_number`, `text_span`, schema compliance, and `ai_extracted` initial status.
- **Permission Isolation Tests**: Pharmacist calling RAG/QA receives 403 or empty oncology scope; Patient A cannot retrieve Patient B's chunks; Caregiver without `cancer` scope cannot ask AI about chemo cycles.
- **Citation & Safety Tests**: Unanswerable queries return explicit uncertainty; adversarial dosing prompts blocked by safety validator.
- **Honest Status Matrix**: Document exactly which providers/capabilities are `Real LLM`, `Mock`, or `Untested`.

---

## 10. Definition of Done
- Worker processes synthetic discharge PDFs end-to-end into `ai_extracted` facts with verifiable page/span references.
- RAG Q&A, consultation prep, and handover drafts return valid `AIGeneration` records with citations and pass all safety/permission evaluation tests.
- Frontend AI widgets clearly display `AI Draft` warnings and clickable source citations.
