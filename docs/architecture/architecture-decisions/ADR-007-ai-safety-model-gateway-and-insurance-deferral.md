# ADR-007: AI Safety Guardrails, Model Gateway & Insurance Deferral

- **Status**: Proposed (Pending Team Alignment on LLM Provider & Language Scope)
- **Owner**: Member 6 (AI Engineering) & Member 1 (Platform Lead)
- **Date**: 2026-12-01

## Context

WaselCare requires multiple AI workflows (OCR extraction, RAG Q&A, plain-language explanation, consultation prep, handover drafts, missing follow-up detection) while obeying strict non-autonomous clinical rules. Meanwhile, Insurance/Claims (`claims/`) appears in the architecture document but must not block the 7-member implementation.

## Decision

1. **Three-Layer AI Separation**:
   - **Shared AI Infrastructure (`app/ai/gateway/`, `app/ai/registry/`, `app/ai/evaluation/`)**: Model Gateway abstraction, prompt/model versioning, mandatory logging to `audit` & `ai_assistant.ai_generations`, and deterministic evaluation harness.
   - **Code-Based Workflow Orchestrator (`app/ai/orchestrator/`)**: Deterministic Python pipelines that authenticate `ActorContext`, pre-filter permitted sources via Member 1's `PolicyEngine` *before* retrieval, invoke capabilities, and run citation + safety validators *before* returning output. Never rely on unconstrained autonomous agents.
   - **Specialized Capabilities (`app/ai/document_intelligence/`, `app/ai/rag/`, `app/ai/capabilities/`)**: Discrete, independently testable capabilities returning structured Pydantic outputs.
2. **Offline / Deterministic Mock Mode**: The Model Gateway MUST support a `mock` / deterministic provider (`LLM_PROVIDER=mock`) alongside configurable API/local providers (`openai`, `gemini`, `ollama`) so CI tests and teammates without API keys can run end-to-end flows reliably.
3. **Hard Clinical Guardrail**: Validators reject or strip prescriptive phrasing ("take X mg", "stop chemo", "you have cancer") unless quoting an explicitly cited clinician-signed record verbatim. Every generated draft carries `ai_status = draft | needs_review`, `model_version`, `generated_at`, and `citations[]`.
4. **Insurance / Claims Deferral**: The `claims/` module is explicitly deferred to post-MVP. Hook points are preserved via `GrantType.claim_evidence` and `Document.document_id` references without building Claims tables, endpoints, or UI in Phases 2–5.
5. **Open Questions Documented for Team Decision**:
   - Primary LLM & embedding provider for live demo (`Gemini`, `OpenAI`, or local `Ollama`).
   - Primary OCR/UI language support (`French` + `English` + optional `Arabic` OCR packs for Tunisian clinical documents).

## Consequences

- **Positive**: Safe, auditable AI outputs; zero CI flakiness; focused team delivery on core care coordination workflows.
