# Team Workflow & Collaboration Protocol

This document defines how seven developers (and their seven AI coding agents) build WaselCare concurrently without stepping on each other's code or creating architectural drift.

---

## 1. Git Branching Model

Keep branching simple and predictable:

```text
main        <- Protected, always demoable / release-ready
  └── develop   <- Integration branch; all feature branches target `develop`
        ├── feat/m1-auth-rbac
        ├── feat/m2-patient-core-profiles
        ├── feat/m2-document-vault
        ├── feat/m3-patient-timeline-ui
        ├── feat/m4-doctor-workspace
        ├── feat/m4-pharmacy-dispensing
        ├── feat/m5-cancer-module
        ├── feat/m7-diabetes-module
        └── feat/m6-doc-extraction-pipeline
```

### Branch Rules
1. **Never commit directly to `main` or `develop`.**
2. **Branch naming**: `<type>/m<member-number>-<short-kebab-topic>` (e.g., `feat/m7-diabetes-glucose-api`, `fix/m1-jwt-refresh`, `docs/m2-update-meds-status`).
3. Keep branches **short-lived and focused** on one slice of your assignment (1–3 days max, or one coherent feature).
4. Rebase or merge from `develop` frequently to catch integration changes early.
5. Merge to `develop` via Pull Request only; merge `develop` to `main` at phase checkpoints after E2E verification.

---

## 2. Standard Task Execution Loop

Every developer + AI agent task follows this exact pipeline:

```text
1. Pick Task from Assignment
        │
        ▼
2. Read AGENTS.md + Module AGENT_GUIDE.md + docs/contracts/*
        │
        ▼
3. Verify File Ownership in docs/team/ownership-map.md
        │
        ├── Need to change another member's file or shared contract?
        │     └── YES -> Open a Contract Change Proposal issue/discussion FIRST
        │
        ▼
4. Implement Incrementally (Backend DTOs/Service/Router + Unit & RBAC Tests)
   *(Use local mock adapters if an upstream dependency isn't merged yet)*
        │
        ▼
5. Update AGENT_GUIDE.md Implementation Status & Checklist
        │
        ▼
6. Open Pull Request targeting `develop` (fill PR template completely)
        │
        ▼
7. Automated Checks + Peer / Lead Review
        │
        ▼
8. Merge to `develop` & Notify Affected Teammates
```

---

## 3. Parallel Development Without Blocking (Mock-First Protocol)

Do **NOT** wait idle when a teammate's module is still in progress:

1. **Backend-to-Backend Dependencies**:
   - Define/read the target module's `interfaces.py` Protocol and Pydantic DTOs from `docs/contracts/`.
   - Create a local test/dev stub inside **your own module** (e.g., `backend/app/modules/<your_module>/mocks.py`) implementing that exact Protocol.
   - Inject the real service vs mock via FastAPI dependency provider / wiring in `app/core/dependencies.py` (coordinated with Member 1 during Phase 4 integration).
2. **Frontend-to-Backend Dependencies**:
   - Build against typed API client interfaces in `frontend/src/lib/api-client/` using synthetic mock responses inside your feature folder (`frontend/src/features/<your_feature>/mocks.ts`) flagged with `NEXT_PUBLIC_USE_MOCKS=true` or feature flags.
   - Never hardcode mock data directly inside JSX components—keep mocks isolated behind an adapter so switching to live endpoints takes one config flip.
3. **Slot Integration (Members 5 & 7 -> Members 3 & 4)**:
   - Member 1 provides the shared `<ConditionModulesSlot />` container (`features/conditions/`) and `ConditionSlotProps` contract.
   - Member 5 builds `<CancerCasePanel />` and Member 7 builds `<DiabetesCasePanel />` matching `ConditionSlotProps` in `docs/contracts/shared-schemas.md`.

---

## 4. Shared Contract Change Protocol

Shared contracts include:
- Anything under `docs/contracts/`
- Anything under `backend/app/shared/` or `backend/app/events/`
- Anything under `frontend/src/lib/`
- Public service interface files (`backend/app/modules/*/interfaces.py`)

**Rule:** Never silently modify a shared contract.
1. Open an issue using `.github/ISSUE_TEMPLATE/contract_change_proposal.md` (or post in team sync with exact diff).
2. Tag **Member 1 (Platform Lead)** and all **affected module owners** listed in [docs/team/ownership-map.md](docs/team/ownership-map.md).
3. Document:
   - What is changing (fields, endpoint, event payload, enum).
   - Backward compatibility impact.
   - Migration plan for existing consumers/mocks.
4. Only implement after agreement, and update `docs/contracts/` in the same PR.

---

## 5. Review & Merge Rules

- **Standard Module PR**: At least **1 review** (by Member 1 or an adjacent interface consumer).
- **Contract / Security / Schema PR**: Requires **Member 1 (Platform Lead)** approval + all affected consumer owners.
- **Cross-Boundary Rule Check**: Reviewers MUST reject any PR that:
  - Modifies files outside the author's owned paths without prior agreement.
  - Imports ORM models from another module's directory.
  - Skips server-side RBAC/consent checks or audit event logging.
  - Uses unapproved enum strings or non-standard error shapes.
  - Marks mock behavior as real integration.
