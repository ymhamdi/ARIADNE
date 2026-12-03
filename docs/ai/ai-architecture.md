# AI Architecture & Separation of Concerns

Owned by **Member 6 (AI Engineering)** under `backend/app/ai/` and `backend/app/workers/`.

---

## 1. Three-Layer AI Architecture

WaselCare separates AI into three distinct layers so models, prompts, and capabilities evolve safely without touching clinical core modules:

```mermaid
flowchart TB
    subgraph L3["Layer 3: Specialized AI Capabilities (app/ai/capabilities/, document_intelligence/, rag/)"]
        DOC_EX["Document Classification & Structured Extraction"]
        RAG_QA["Patient Q&A (RAG with Citations)"]
        PLAIN["Plain-Language Explanation"]
        PREP["Consultation Prep Summary"]
        HAND["Clinical Handover Draft"]
        FLAGS["Care-Gap & Medication Inconsistency Flags"]
    end

    subgraph L2["Layer 2: Deterministic Code-Based Orchestrator (app/ai/orchestrator/)"]
        AUTH_PRE["1. Permission & Scope Pre-Filter (via Member 1 PolicyEngine)"]
        CTX_LOAD["2. Context Fetcher (via Module Service Interfaces ONLY)"]
        ROUTER["3. Task Router & Condition Capability Selector"]
        SAFE_VAL["4. Schema, Citation & Clinical-Safety Validator"]
        LOG_GEN["5. AIGeneration & Audit Persistence"]
    end

    subgraph L1["Layer 1: Shared AI Infrastructure (app/ai/gateway/, registry/, evaluation/)"]
        GW["Model Gateway (LLM + Embeddings + Mock Provider)"]
        REG["Prompt & Model Registry (Versioned Templates)"]
        EVAL["Offline Evaluation Harness (Golden Synthetic Suites)"]
    end

    L3 --> L2 --> L1
```

---

## 2. Hard AI Boundaries

1. **Permission First**: AI NEVER fetches database rows directly across modules or bypasses RBAC. It requests an `allowed_categories` list from Member 1's `PolicyEngine` for the calling `(ActorContext, patient_id)` and filters RAG chunks + context DTOs **before** prompt assembly.
2. **No Autonomous Clinical Decisions**: AI cannot diagnose conditions, order tests, issue/modify prescriptions, recommend insulin/chemotherapy dose changes, or triage urgent symptoms autonomously.
3. **Visible Draft Status**: All generated summaries, explanations, and handovers return `ai_status: "draft" | "needs_review"` with explicit `citations[]` and `model_version`.
4. **Honest Feature Status Tracking**: Every capability must declare whether it is `Implemented (Real LLM)`, `Simulated (Mock Gateway)`, `Proposed`, or `Untested` in `docs/modules/ai-assistant/AGENT_GUIDE.md`.
