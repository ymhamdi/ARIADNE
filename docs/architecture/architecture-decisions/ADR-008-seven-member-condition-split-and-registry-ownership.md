# ADR-008: Seven-Member Split for Cancer & Diabetes Modules and Shared Registry Ownership

- **Status**: Accepted
- **Owner**: Member 1 (Platform & Integration Lead)
- **Date**: 2026-12-01

## Context

Originally, one workstream (Member 5) owned `condition_registry`, `cancer`, `diabetes`, and `frontend/src/features/conditions/`. The team expanded to **7 developers** so that **Cancer** and **Diabetes** are each developed by a dedicated owner without file ownership overlap or mutual blocking.

## Decision

1. **Seven-Member Assignment Split**:
   - **Member 5**: Owns the **Cancer Module** (`backend/app/modules/cancer/`, `frontend/src/features/cancer/`, `frontend/tests/cancer/`, `docs/modules/cancer/AGENT_GUIDE.md`).
   - **Member 7**: Owns the **Diabetes Module** (`backend/app/modules/diabetes/`, `frontend/src/features/diabetes/`, `frontend/tests/diabetes/`, `docs/modules/diabetes/AGENT_GUIDE.md`).
   - **Member 6**: Remains **AI Engineering** (unchanged member number so existing AI specs and assignments stay stable).
2. **Shared Registry Ownership (`Member 1`)**:
   - **Member 1** owns `backend/app/modules/condition_registry/` (`condition_registry` schema, `ConditionCase` registry, `ConditionRegistryServiceProtocol`) and `frontend/src/features/conditions/` (shared `<ConditionCaseBadges />` and `<ConditionModulesSlot />` container).
   - Both Member 5 (`cancer`) and Member 7 (`diabetes`) plug symmetrically into Member 1's `condition_registry` service interface and `ConditionSlotProps` contract without touching each other's files or schemas.

## Consequences

- **Positive**: 100% independent parallel development for Cancer and Diabetes; zero shared-file conflicts; Member 6 numbering remains unaffected.
- **Trade-offs**: Member 1 implements/maintains the lightweight `condition_registry` router & slot container alongside platform contracts.
