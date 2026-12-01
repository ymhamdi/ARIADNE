# Architecture Decision Log (ADR)

This directory records key architectural decisions, resolutions to inconsistencies found during Phase 0 inspection of `WaselCare_Full_System_Architecture.md`, and pending team choices.

---

## Decision Index

| ADR | Title | Status | Summary |
|---|---|---|---|
| [ADR-001](ADR-001-modular-monolith-and-tech-stack.md) | Modular Monolith, Tech Stack & Toolchain Baseline | **Proposed** (Team Review) | FastAPI modular monolith, PostgreSQL 16 + pgvector, single Next.js App Router web app, DB-backed async jobs, `npm` fallback where `pnpm` is absent |
| [ADR-002](ADR-002-postgres-schema-isolation-and-shared-ids.md) | PostgreSQL Schema Isolation & Shared Identifiers | **Accepted** | One schema per domain module, zero cross-module ORM imports, service interfaces + internal event bus |
| [ADR-003](ADR-003-unified-access-grants-and-consent-history.md) | Unified Access Grants & Immutable Consent History | **Accepted** | Unifies `PatientAccessGrant`, `CaregiverGrant`, and future `ClaimAccessGrant` under one enforcement policy backed by `ConsentRecord` |
| [ADR-004](ADR-004-patient-identity-split-and-medication-ownership.md) | Patient Identity Split, Medication Reconciliation & Observations | **Accepted** | Separates `iam.User` from claimable `patient_core.Patient`; resolves `MedicationStatement` vs `Prescription` and Core vs Condition metrics |
| [ADR-005](ADR-005-document-vault-vs-ai-extraction-split.md) | Document Vault vs AI Extraction Boundary & Canonical Enums | **Accepted** | Splits Member 2 Document Vault from Member 6 AI Extraction pipeline; unifies `VerificationStatus` and `AIOutputStatus` enums |
| [ADR-006](ADR-006-materialized-timeline-projection-and-async-jobs.md) | Materialized Timeline Projection & Async Job Queue | **Accepted** | Event-driven `timeline_events` projection table + PostgreSQL-backed `DocumentProcessingJob` queue (no mandatory Celery/RabbitMQ in MVP) |
| [ADR-007](ADR-007-ai-safety-model-gateway-and-insurance-deferral.md) | AI Safety Guardrails, Model Gateway & Insurance Deferral | **Proposed** (Team Review) | Deterministic orchestrator, offline/mock Model Gateway provider support, clinician sign-off rules, and deferring Insurance (`claims/`) post-MVP |
| [ADR-008](ADR-008-seven-member-condition-split-and-registry-ownership.md) | Seven-Member Split for Cancer & Diabetes + Registry Ownership | **Accepted** | Splits Cancer (Member 5) and Diabetes (Member 7) into separate workstreams; assigns shared `condition_registry` and `features/conditions/` slot container to Member 1 |

---

## How to Propose or Amend an ADR

1. Copy the format of an existing ADR (`ADR-00X-kebab-title.md`).
2. Mark status as `Proposed` and open a PR tagging **Member 1 (Platform Lead)** and affected module owners.
3. Once agreed, update status to `Accepted` (or `Superseded by ADR-00Y` if replacing an older decision).
