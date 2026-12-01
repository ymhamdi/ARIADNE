# AGENTS.md — Global Instructions for All WaselCare Developers & AI Coding Agents

> **Read this file completely before reading or modifying any code in this repository.**
> Every developer runs their own AI coding agent. This file is the shared constitution that keeps seven independent agents aligned without cross-agent chat.

---

## 1. Mission & Product Guardrail

**WaselCare** is a role-based, modular healthcare coordination platform built around:
1. One longitudinal **Patient Core** per patient.
2. Reusable **Condition Modules** (`cancer`, `diabetes`, extensible later) linked to that shared patient identity.
3. Permission-controlled **Actor Workspaces** (Patient, Doctor/Clinic, Pharmacist, Caregiver; Insurance deferred).
4. Grounded, non-autonomous **AI Assistance** layered over permission-filtered records.

**Scope guardrail:** Every feature must directly improve **access**, **information continuity**, **care coordination**, or **follow-up**. Do not add unrelated features.

---

## 2. Hard Non-Negotiable Rules (NEVER Violate)

### Clinical & AI Safety
1. **NO autonomous clinical actions.** AI must NEVER diagnose, triage autonomously, issue or alter prescriptions, adjust medication/insulin/chemotherapy doses, or block care.
2. **Distinguish provenance & verification status.** A self-reported value, an AI-extracted candidate fact, a patient-confirmed fact, and a clinician-signed record must NEVER look identical in APIs or UI.
3. **AI outputs are drafts.** Every generated summary, handover, or extracted fact defaults to `draft` / `ai_extracted` and requires explicit human confirmation (`patient_confirmed` or `clinician_verified` / `approved`) before entering authoritative clinical records.
4. **Safe uncertainty.** Missing or conflicting records must be surfaced as *"follow-up status unknown / pending"* or flagged for human review—never guessed or treated as patient non-compliance.
5. **Synthetic data ONLY.** Never commit, seed, or test with real patient data, PII, or credentials.

### Security & Access Control
6. **Least privilege by design.** Every endpoint enforces `Authentication + Active Role/Org Membership + Patient Relationship/Grant + Data Scope + Purpose` on the **server**. Hiding UI buttons is NOT security.
7. **Pharmacists & Caregivers are strictly scoped.** Pharmacists see prescription verification & dispensing context only—never full medical history or oncology/diabetes notes. Caregivers see only explicitly delegated actions and categories.
8. **Private file storage.** Original documents must never be exposed at unauthenticated or predictable public URLs. Serve files only via authorized backend download streams or short-lived signed URLs after access validation.
9. **Append-only auditing.** Every read of patient-scoped data, write operation, consent change, prescription verification, dispense event, and AI invocation must emit an `AuditEvent`.

### Modularity & Team Coordination
10. **Strict file & module ownership.** Only edit files inside your assigned ownership paths in [docs/team/ownership-map.md](docs/team/ownership-map.md). Never modify another member's module files without explicit PR agreement.
11. **No cross-module database queries.** Module A MUST NEVER import Module B's SQLAlchemy ORM models or issue SQL queries against Module B's schema/tables. Communicate exclusively via documented Python **Service Interfaces** (`interfaces.py`) or internal **Domain Events** (`app/events/`).
12. **Contracts first.** Never silently change a shared schema, REST endpoint path, status enum, or event payload in `docs/contracts/` or `backend/app/shared/`. Propose changes via PR and notify affected teammates.
13. **Honest status reporting.** Never label a simulated/mock integration as real, and never mark unfinished features as working.

---

## 3. Repository Orientation Map

Read these in order when starting any task:

1. **System Architecture**: [docs/architecture/system-overview.md](docs/architecture/system-overview.md)
2. **Module Boundaries**: [docs/architecture/module-boundaries.md](docs/architecture/module-boundaries.md)
3. **Architecture Decisions (ADRs)**: [docs/architecture/architecture-decisions/README.md](docs/architecture/architecture-decisions/README.md)
4. **Shared Contracts**: [docs/contracts/api-contracts.md](docs/contracts/api-contracts.md), [docs/contracts/shared-schemas.md](docs/contracts/shared-schemas.md), [docs/contracts/data-dictionary.md](docs/contracts/data-dictionary.md), [docs/contracts/event-contracts.md](docs/contracts/event-contracts.md), [docs/contracts/error-handling.md](docs/contracts/error-handling.md)
5. **Security Model**: [docs/security/authorization-rbac.md](docs/security/authorization-rbac.md), [docs/security/consent-and-permissions.md](docs/security/consent-and-permissions.md)
6. **AI Contract**: [docs/ai/ai-architecture.md](docs/ai/ai-architecture.md), [docs/ai/ai-safety-and-evaluation.md](docs/ai/ai-safety-and-evaluation.md)
7. **Ownership & Roster**: [docs/team/ownership-map.md](docs/team/ownership-map.md), [docs/team/team-roster.md](docs/team/team-roster.md)
8. **Your Assignment**: `docs/team/assignments/member-0X-*.md`
9. **Your Module Guide(s)**: `docs/modules/<module>/AGENT_GUIDE.md`

---

## 4. Planned Monorepo Directory Structure

> Note: Directories marked `(Phase 2+)` will be scaffolded by Member 1 during Phase 2.

```text
/
├── AGENTS.md                        # You are here
├── README.md
├── CONTRIBUTING.md
├── TEAM_WORKFLOW.md
├── .gitignore
├── docker-compose.yml               # (Phase 2) PostgreSQL+pgvector, backend, worker, frontend
├── docs/                            # (Phase 1 - COMPLETE) Architecture, contracts, guides, assignments
├── backend/                         # (Phase 2+) FastAPI Modular Monolith
│   ├── alembic/                     # DB migrations
│   └── app/
│       ├── main.py                  # FastAPI entrypoint
│       ├── core/                    # Settings, DB engine/session, logging
│       ├── shared/                  # Base schemas, UUID/timestamp helpers, canonical enums, errors
│       ├── security/                # Auth, RBAC, consent policy engine, access grants
│       ├── events/                  # In-process typed domain event bus
│       ├── api/v1/router.py         # Top-level module router aggregator
│       ├── workers/                 # Async worker for DocumentProcessingJob & embeddings
│       ├── ai/                      # Shared AI infra, orchestrator, doc intelligence, RAG, capabilities
│       └── modules/
│           ├── organizations/       # Member 1: Orgs, memberships, care teams
│           ├── audit/               # Member 1: Append-only audit events
│           ├── patient_core/        # Member 2: Profile, history, allergies, obs, encounters, timeline
│           ├── documents/           # Member 2: Document vault, storage, jobs, fact review
│           ├── medication/          # Member 2: MedicationStatement, prescriptions, dispensing
│           ├── caregivers/          # Member 2: Caregiver invitations & delegated task views
│           ├── coordination/        # Member 4: Care plans, tasks, appointments, referrals
│           ├── workspaces/          # Member 4: Doctor/Clinic/Pharmacy workspace aggregation APIs
│           ├── condition_registry/  # Member 1: Active condition cases directory per patient
│           ├── cancer/              # Member 5: Cancer case, treatment plans, sessions, symptoms
│           └── diabetes/            # Member 7: Diabetes case, glucose, HbA1c, monitoring plans
└── frontend/                        # (Phase 2+) Next.js App Router + TypeScript + Tailwind
    └── src/
        ├── app/
        │   ├── (auth)/              # Member 1: Login, role/org context selector
        │   ├── (patient)/           # Member 3: Patient routes
        │   ├── (caregiver)/         # Member 3: Caregiver routes
        │   ├── (doctor)/            # Member 4: Doctor routes
        │   ├── (clinic)/            # Member 4: Clinic routes
        │   └── (pharmacy)/          # Member 4: Pharmacy routes
        ├── lib/                     # Member 1: API client, auth context, shared TS types
        ├── components/              # Member 1: Shared UI primitives & layout shell
        └── features/                # Isolated domain feature modules
            ├── patient-dashboard/   # Member 3
            ├── timeline/            # Member 3
            ├── document-vault/      # Member 3
            ├── patient-medications/ # Member 3
            ├── caregiver-access/    # Member 3
            ├── doctor-workspace/    # Member 4
            ├── clinic-workspace/    # Member 4
            ├── pharmacy-workspace/  # Member 4
            ├── care-coordination/   # Member 4
            ├── conditions/          # Member 1 (Shared condition case slot container & badges)
            ├── cancer/              # Member 5
            ├── diabetes/            # Member 7
            └── ai-assistant/        # Member 6
```

---

## 5. Standard Agent Execution Loop

Whenever you (an AI coding agent) receive a task for a teammate:

1. **Identify your member role** and verify the target files are inside your owned paths in [docs/team/ownership-map.md](docs/team/ownership-map.md).
2. **Read the module `AGENT_GUIDE.md`** and relevant **Workflow doc** in `docs/workflows/`.
3. **Check `docs/contracts/`** for exact field names, enums, API response envelopes, and error codes. Do NOT invent your own IDs, enum strings, or wrapper formats.
4. **If a dependency module is not yet implemented**, code against its documented service interface / HTTP contract using a **local mock adapter** marked explicitly as `MOCK_ADAPTER`—never wait passively or hack into another module's internals.
5. **If a shared contract needs changing**, STOP before modifying `app/shared/` or `docs/contracts/`. Draft a Contract Change Proposal (see [TEAM_WORKFLOW.md](TEAM_WORKFLOW.md)) and wait for Member 1 approval.
6. **Implement in small, verifiable chunks** with docstrings, type annotations, and server-side RBAC/consent enforcement.
7. **Write tests** covering unit logic, schema validation, RBAC negative tests (403/404), and contract conformance using synthetic data only.
8. **Update documentation** (`AGENT_GUIDE.md` implementation status table, contract docs if approved) before opening a PR.
