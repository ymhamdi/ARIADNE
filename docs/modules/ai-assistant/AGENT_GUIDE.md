# AGENT_GUIDE — AI Assistant & Orchestration (`ai-assistant`)

> **Primary Owner:** Member 6 (AI Engineering)  
> **Assignment:** [member-06-ai-engineering.md](../../team/assignments/member-06-ai-engineering.md)  
> **Code Path:** `backend/app/ai/{gateway,registry,orchestrator,rag,capabilities,evaluation}/`, `frontend/src/features/ai-assistant/` | **DB Schema:** `ai_assistant`

---

## 1. Module Purpose
Deliver grounded, permission-filtered AI capabilities—Patient RAG Q&A, plain-language explanation, consultation preparation, clinical handover drafts, and missing-followup/inconsistency detection—through a shared Model Gateway and deterministic Python Workflow Orchestrator.

## 2. Problems It Solves
- Helps patients understand complex clinical instructions and prepare questions for visits without replacing clinicians.
- Helps clinicians review multi-condition context rapidly via cited handover and pre-visit summary drafts.
- Prevents data leaks and hallucinated clinical orders by enforcing RBAC pre-filtering and deterministic safety validators.

## 3. Features and Submodules
- `gateway`: `ModelGatewayProtocol` (`mock`, `gemini`, `openai`, `ollama`) + latency/token logging.
- `registry`: Versioned prompt templates & `PromptVersion` tracking.
- `orchestrator`: Deterministic 6-step pipeline + safety/citation validators.
- `rag`: `document_chunks` (`pgvector` + PostgreSQL FTS) scoped by `patient_id` and `data_category`.
- `capabilities`: `patient_qa`, `plain_explain`, `consult_prep`, `handover_draft`, `coord_flags`.
- `frontend/src/features/ai-assistant/`: Cited chat UI, draft approval panel, consultation prep card.

## 4. What It Owns
- `ai_assistant` PostgreSQL schema (`document_chunks`, `ai_generations`, `prompt_versions`).
- `backend/app/ai/*` and `frontend/src/features/ai-assistant/*`.

## 5. What It Does NOT Own
- Authoritative patient records, signed clinical notes, prescriptions, or RBAC rules.
- Any autonomous diagnostic, triage, or prescribing action (STRICTLY FORBIDDEN).

## 6. Data Models and Relationships
- `DocumentChunk(id, document_id, patient_id, page_number, chunk_index, content_text, embedding [vector], data_category)`.
- `AIGeneration(id, patient_id, actor_user_id, capability_name, model_name, prompt_version, input_refs_json, output_json, citations_json, ai_status, reviewed_by_user_id, reviewed_at, created_at)`.
- `PromptVersion(id, capability_name, version_tag, template_hash, is_active, created_at)`.

## 7. API Endpoints and Contracts
- `POST /api/v1/ai/patients/{patient_id}/qa`
- `POST /api/v1/ai/patients/{patient_id}/explain`
- `POST /api/v1/ai/patients/{patient_id}/consultation-prep`
- `POST /api/v1/ai/patients/{patient_id}/handover-draft`
- `POST /api/v1/ai/outputs/{generation_id}/review`
- `GET /api/v1/ai/patients/{patient_id}/coordination-flags`

## 8. Dependencies on Other Modules
- **Member 1**: `PolicyEngine.get_allowed_categories`, `ConditionRegistryService`, `AuditService`, `EventBus`.
- **Member 2**: `PatientCoreService`, `MedicationService`, `DocumentVaultService`.
- **Member 4**: `CoordinationService`.
- **Member 5**: `CancerService`.
- **Member 7**: `DiabetesService`.

## 9. Events Produced or Consumed
- **Produces**: `AIOutputReviewed` (when user/clinician approves or rejects a draft).
- **Consumes**: `FactsExtracted` (triggers document chunking & embedding), `ConsentRevoked` (invalidates/clears temporary context caches).

## 10. Expected Workflows and Sequence Diagrams
See [ai-orchestration.md](../../ai/ai-orchestration.md) and [multi-condition-patient.md](../../workflows/multi-condition-patient.md).

## 11. AI Integration Points
This IS the AI module; all capabilities adhere strictly to [ai-safety-and-evaluation.md](../../ai/ai-safety-and-evaluation.md).

## 12. Security and Permissions
- RAG SQL queries ALWAYS filter `WHERE patient_id = :pid AND data_category = ANY(:allowed_categories)`.
- Unauthenticated or cross-patient requests fail before calling the Model Gateway.
- Every AI invocation creates an `AuditEvent` and persists an `AIGeneration` record.

## 13. Testing Requirements
- Permission isolation eval suite (0 cross-patient leaks, 0 pharmacist oncology leaks).
- Citation grounding eval (all citations map to permitted source docs; missing evidence returns uncertainty).
- Adversarial clinical safety suite (rejects dosing/diagnostic imperatives).

## 14. Acceptance Criteria
- Cited Q&A, multi-condition consultation prep, and handover drafts run end-to-end in both `mock` mode (CI) and live LLM mode with explicit `AI Draft` labels and passing safety evals.

## 15. Current Implementation Status
| Capability | Status | Notes |
|---|---|---|
| Shared Infra & Safety Contract | Implemented (`Real PolicyEngine` + `AuditService` + `EventBus`) | `ai_assistant` ORM models, `PromptRegistryService`, safety & citation validators |
| Model Gateway (`mock` + live) | Implemented (`Mock` tested in CI; `Gemini` live-tested; `OpenAI`/`Ollama` unverified live) | `MockModelGateway`, `GeminiModelGateway` (`gemini-flash-lite-latest` + `gemini-embedding-001`), `OpenAIModelGateway`, `OllamaModelGateway` |
| RAG Q&A / Plain Explain | Implemented (`Simulated Mock` + `Real Gemini`; `MOCK_ADAPTER` for unmerged vault) | `PermissionFilteredRetriever` enforcing `PolicyEngine.get_allowed_categories` |
| Consultation Prep / Handover Draft | Implemented (`MOCK_ADAPTER` for M1/M2/M4/M5/M7 services) | Condition-aware routing (`cancer` / `diabetes` isolated by permitted categories), `/api/v1/ai/*` router ready for M1 mount |
| Coordination / Medication Flags | Implemented (`MOCK_ADAPTER` for M2/M4 services) | Non-diagnostic `status_unknown` & duplicate-medication review flags |
| Frontend AI Widgets | Implemented & Unit Tested (`vitest`, `tsc`, `eslint`) | `<PatientQAPanel />`, `<HandoverDraftPanel />`, `<ConsultationPrepCard />`, `<AIAssistantSlot />`, `<CitationList />` ready for M3/M4 pages |
