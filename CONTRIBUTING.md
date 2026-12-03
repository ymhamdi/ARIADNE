# Contributing to WaselCare

Welcome to the WaselCare engineering team. These guidelines apply equally to human developers and their AI coding assistants.

---

## 1. Core Engineering Standards

### Python Backend (`backend/`)
- **Python Version**: 3.10+ (explicit type annotations on all public functions, service interfaces, and Pydantic schemas).
- **Formatting & Linting**: `ruff` (lint + import sorting + formatting) and `mypy` strict/typed checking on `app/shared/` and module `interfaces.py`.
- **Schema Validation**: Pydantic v2 (`BaseModel`, `ConfigDict(from_attributes=True)`). Never pass raw SQLAlchemy ORM instances across module boundaries or out of API routers—always convert to Pydantic DTOs.
- **Database Access**: SQLAlchemy 2.x async/sync sessions via dependency injection. Every module only touches tables in its own PostgreSQL schema (`patient_core`, `documents`, `medication`, `coordination`, `cancer`, `diabetes`, `ai_assistant`, `iam`, `audit`).
- **Docstrings & Comments**: Concise module/class/function docstrings explaining domain contracts; inline comments explain *why* (especially clinical safety or permission nuances), not *what*.

### TypeScript Frontend (`frontend/`)
- **Framework**: Next.js (App Router), TypeScript (`strict: true`), Tailwind CSS.
- **Formatting & Linting**: `eslint`, `prettier`, and `tsc --noEmit` must pass before PRs.
- **API Consumption**: Always call the backend via `frontend/src/lib/api-client/` with typed DTOs synchronized with `docs/contracts/`. Never use raw `fetch` with untyped `any`.
- **UI Safety Badges**: Whenever displaying clinical facts, symptoms, extracted data, or AI drafts, render explicit provenance/status badges (`Clinician Verified`, `Patient Confirmed`, `Self-Reported`, `AI Extracted — Review Needed`, `AI Draft`).

---

## 2. Testing Requirements

Every PR introducing or modifying code MUST include tests in the appropriate layer:

| Test Type | Required For | Rule |
|---|---|---|
| **Unit Tests** | Domain logic, validation rules, trend calculations, state machines | Fast, isolated, no external network calls |
| **RBAC / Permission Tests** | Every new or updated endpoint | Must test **deny** cases (wrong role, revoked grant, wrong org, cross-patient access -> 403/404) |
| **Contract Tests** | Service interfaces (`interfaces.py`), event payloads, REST schemas | Must match `docs/contracts/` definitions |
| **Integration Tests** | Cross-module workflows (Phase 4+) | Must test real DB transactions and domain event side effects |
| **AI Evaluation Tests** | Extraction schemas, RAG citation presence, safety guardrails | Use deterministic synthetic fixtures; verify zero autonomous clinical directives |

All tests MUST use **synthetic fixtures only**. Never copy real medical PDFs or personal records into test directories.

---

## 3. Commit Message Convention

Use Conventional Commits with module scope:

```text
<type>(<module-or-scope>): <short imperative summary>

Examples:
docs(contracts): standardize VerificationStatus enum across modules
feat(patient-core): add Allergy CRUD endpoints and timeline event emission
feat(cancer): implement chemo cycle and treatment session tracking
fix(security): enforce grant expiry check on document download
test(diabetes): add RBAC negative tests for glucose readings
```

Valid types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `ci`.

---

## 4. Security & Secrets Hygiene

- Never commit `.env`, API keys, JWT secrets, database passwords, or private TLS certificates.
- Never log PII or raw medical content in standard application logs; log `request_id`, `actor_id`, `patient_id` (UUID), and `action` only.
- Never bypass `require_patient_access(...)` dependencies in FastAPI routes, even for "demo shortcuts".

---

## 5. Documentation Sync Rule

A feature PR is **not complete** until:
1. Its module `docs/modules/<module>/AGENT_GUIDE.md` updates Section 15 (*Current Implementation Status*).
2. Any newly added endpoints or events match `docs/contracts/`.
3. Any deviation from an existing ADR is documented in `docs/architecture/architecture-decisions/`.
