# WaselCare Documentation Index

This directory is the single source of truth for WaselCare's architecture, data/API contracts, security model, AI governance, module boundaries, team ownership, and end-to-end workflows.

---

## Navigation

### 1. Architecture & Decisions
- [System Overview](architecture/system-overview.md) — Visual map of modules, actors, and seven-member ownership
- [Module Boundaries](architecture/module-boundaries.md) — Strict domain boundaries, allowed imports, and extension hooks
- [Data Architecture](architecture/data-architecture.md) — PostgreSQL schema isolation, ER model, provenance, and timeline projection
- [Communication Flows](architecture/communication-flows.md) — Sync service calls, REST APIs, and internal domain events
- [Architecture Decision Log (ADRs)](architecture/architecture-decisions/README.md) — Binding decisions and resolved architectural inconsistencies

### 2. Shared Contracts
- [API Contracts](contracts/api-contracts.md) — URL conventions, auth headers, pagination, and canonical endpoints
- [Data Dictionary](contracts/data-dictionary.md) — Authoritative field definitions across modules
- [Shared Schemas](contracts/shared-schemas.md) — Identifiers, common metadata, canonical enums, and shared DTOs
- [Event Contracts](contracts/event-contracts.md) — Internal domain event schemas, producers, and subscribers
- [Error Handling](contracts/error-handling.md) — Unified RFC-style error envelope and canonical error codes

### 3. Security & Privacy
- [Authentication](security/authentication.md) — JWT tokens, active role/org context headers, session security
- [Authorization & RBAC](security/authorization-rbac.md) — 5-gate policy engine and actor permission matrix
- [Consent & Permissions](security/consent-and-permissions.md) — Explicit grants, caregiver delegation, and immutable consent history
- [Medical Data Privacy](security/medical-data-privacy.md) — Private storage, encryption, auditability, synthetic data policy

### 4. AI Architecture & Safety
- [AI Architecture](ai/ai-architecture.md) — 3-layer separation (Shared Infra, Orchestrator, Capabilities)
- [AI Orchestration](ai/ai-orchestration.md) — Deterministic code-based workflow pipelines
- [Model Registry](ai/model-registry.md) — Prompt versioning, model gateway configuration, mock/offline modes
- [AI Safety & Evaluation](ai/ai-safety-and-evaluation.md) — Clinical guardrails, citation verification, golden eval suite

### 5. Module Guides (`AGENT_GUIDE.md`)
- [Platform & IAM](modules/platform-iam/AGENT_GUIDE.md) — Member 1
- [Patient Core](modules/patient-core/AGENT_GUIDE.md) — Member 2
- [Medication Core](modules/medication-core/AGENT_GUIDE.md) — Member 2
- [Patient Workspace](modules/patient-workspace/AGENT_GUIDE.md) — Member 3
- [Caregiver Access](modules/caregiver-access/AGENT_GUIDE.md) — Member 3 (UI) + Member 2 (API)
- [Doctor Workspace](modules/doctor-workspace/AGENT_GUIDE.md) — Member 4
- [Pharmacy Workspace](modules/pharmacy-workspace/AGENT_GUIDE.md) — Member 4
- [Care Coordination](modules/care-coordination/AGENT_GUIDE.md) — Member 4
- [Cancer Module](modules/cancer/AGENT_GUIDE.md) — Member 5
- [Diabetes Module](modules/diabetes/AGENT_GUIDE.md) — Member 7
- [Document Intelligence](modules/document-intelligence/AGENT_GUIDE.md) — Member 6 (Pipeline) + Member 2 (Vault)
- [AI Assistant](modules/ai-assistant/AGENT_GUIDE.md) — Member 6

### 6. Team Coordination & Assignments
- [Team Roster](team/team-roster.md)
- [Ownership Map](team/ownership-map.md)
- [Communication Protocol](team/communication-protocol.md)
- [Integration Checklist](team/integration-checklist.md)
- Assignments: [Member 1](team/assignments/member-01-platform.md) | [Member 2](team/assignments/member-02-patient-core.md) | [Member 3](team/assignments/member-03-patient-frontend.md) | [Member 4](team/assignments/member-04-professional-workspaces.md) | [Member 5](team/assignments/member-05-cancer-module.md) | [Member 6](team/assignments/member-06-ai-engineering.md) | [Member 7](team/assignments/member-07-diabetes-module.md)

### 7. End-to-End Workflows
- [Patient Registration](workflows/patient-registration.md)
- [Document Processing](workflows/document-processing.md)
- [Doctor Consultation](workflows/doctor-consultation.md)
- [Prescription & Dispensing](workflows/prescription-and-dispensing.md)
- [Multi-Condition Patient (Cancer + Diabetes)](workflows/multi-condition-patient.md)
