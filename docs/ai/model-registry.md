# Model & Prompt Registry

Owned by **Member 6 (AI Engineering)** in `backend/app/ai/registry/` and `backend/app/ai/gateway/`.

---

## 1. Model Gateway Provider Abstraction

`ModelGatewayProtocol` decouples business capabilities from LLM/embedding vendors via environment configuration:

| `LLM_PROVIDER` | Mode | Purpose |
|---|---|---|
| `mock` | **Deterministic offline stub** | Default in CI/automated tests and offline dev; returns predictable structured JSON & citations from synthetic fixtures |
| `gemini` | Google Gemini API | Primary cloud LLM + embeddings when API key configured |
| `openai` | OpenAI-compatible API | Alternative cloud/proxy endpoint |
| `ollama` | Local self-hosted model | Privacy-preserving local inference for offline/on-prem demos |

---

## 2. Prompt Versioning Rules

1. Every prompt lives in version-controlled template files under `backend/app/ai/registry/prompts/<capability>/<version>.yaml` (or `.py` template registry).
2. Prompts MUST include:
   - `capability_name` (`doc_extract`, `patient_qa`, `plain_explain`, `consult_prep`, `handover_draft`, `coord_flags`)
   - `version` (e.g., `v1.0.0`)
   - `system_guardrails` (explicit instruction: never diagnose, never recommend dose changes, cite exact source IDs/pages, state `"Not found in permitted records"` when evidence is absent)
   - `output_schema_ref` (Pydantic model name)
3. Every `AIGeneration` DB row records `(model_provider, model_name, prompt_version)` so outputs remain reproducible and auditable.
