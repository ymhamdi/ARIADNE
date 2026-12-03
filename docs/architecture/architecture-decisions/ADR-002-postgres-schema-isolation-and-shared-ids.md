# ADR-002: PostgreSQL Schema Isolation & Shared Identifiers

- **Status**: Accepted
- **Owner**: Member 1 (Platform & Integration Lead)
- **Date**: 2026-12-01

## Context

The architecture specifies: *"No direct database access between independently owned modules"* while running in a single PostgreSQL database. Without explicit boundaries, developers and AI agents naturally import ORM models from neighboring modules to perform convenient SQL joins.

## Decision

1. **Schema-per-Module**: Every backend domain module writes exclusively to its dedicated PostgreSQL schema (`iam`, `audit`, `patient_core`, `documents`, `medication`, `caregivers`, `coordination`, `condition_registry`, `cancer`, `diabetes`, `ai_assistant`).
2. **No Cross-Module ORM Imports**: Python imports across `backend/app/modules/<other>` are restricted strictly to `<other>.interfaces` (Protocol definitions and Pydantic DTOs) and `app.shared` / `app.events`.
3. **Standard Primary Identifiers**: All entities use **UUID** (`uuid.UUID`, serialized as lowercase hyphenated UUID strings in JSON and prefixed display codes optionally in UI only—do not rely on brittle string prefixes like `pat_001` as primary keys in DB).
4. **Logical Cross-Schema References**: Tables reference `patient_id`, `user_id`, `organization_id`, `document_id`, and `condition_case_id` as typed UUID columns. Database-level foreign keys across schemas are limited to immutable anchor IDs (`patient_core.patients.id`, `iam.users.id`, `condition_registry.condition_cases.id`) or validated via service calls.

## Consequences

- **Positive**: Any module can evolve its internal schema or eventually extract into a standalone service with minimal refactoring.
- **Negative**: Cross-module views (such as the Doctor Workspace brief) compose multiple typed service DTOs rather than writing one mega SQL query.
