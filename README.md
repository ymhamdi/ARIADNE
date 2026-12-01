# WaselCare

> **One patient, one shared care context, many authorized participants — without giving every participant access to everything.**

WaselCare is an AI-powered, modular healthcare coordination platform organized around three core dimensions:

1. **Multi-Actor Workspaces**: Dedicated, least-privilege workspaces for Patients, Doctors/Clinics, Pharmacists, Caregivers, and (as a future extension) Insurers.
2. **Modular Patient Data Architecture**: A longitudinal **Patient Core** shared across every condition module (starting with **Cancer** and **Diabetes**), enabling multi-condition continuity without duplicating patient data.
3. **Traceable Shared AI Infrastructure**: Code-orchestrated document intelligence, grounded RAG Q&A, consultation preparation, and coordination support where AI outputs remain distinguishable drafts requiring human confirmation—never autonomous clinical decisions.

---

## Project Status

| Phase | Scope | Status |
|---|---|---|
| **Phase 0** | Repository inspection, gap/inconsistency analysis, stack & layout proposal | Completed |
| **Phase 1** | Documentation system, module ownership, shared contracts, ADRs, team workflow, member assignments | Completed |
| **Phase 2** | Technical foundation (FastAPI & Next.js skeletons, PostgreSQL + pgvector, auth/RBAC, Docker Compose) | Implemented (Pending live Postgres/Docker & Git init) |
| **Phase 3** | Independent module development with mock adapters | Ready to Start |
| **Phase 4** | Cross-module integration (Core + Conditions + Workspaces + AI) | Not Started |
| **Phase 5** | Synthetic data seeding, E2E scenario validation, demo polish | Not Started |

> [!IMPORTANT]
> **Current Repository State:** Phase 0, Phase 1 documentation/contracts, and Phase 2 technical foundation (`backend/`, `frontend/`, `docker-compose.yml`, `.github/workflows/ci.yml`) are in place. Backend unit/RBAC tests pass against an in-memory SQLite schema map (`8/8`), and frontend checks pass (`tsc`, `eslint`, `vitest` `2/2`, `next build`), while live PostgreSQL (`pgvector`) + Alembic execution via `docker compose up` and `git init` remain to be verified once Docker and Git branches are initialized on the team environment.

---

## Quick Start for Developers & AI Coding Agents

Every developer and AI agent working on WaselCare should read these documents before writing code:

1. **[AGENTS.md](AGENTS.md)** — Global rules, architectural boundaries, non-negotiables, and AI agent instructions.
2. **[TEAM_WORKFLOW.md](TEAM_WORKFLOW.md)** — Branching strategy, PR process, contract-change protocol, and mock-first development rules.
3. **[CONTRIBUTING.md](CONTRIBUTING.md)** — Code style, testing gates, commit conventions, and documentation sync rules.
4. **Your Assignment File** in [docs/team/assignments/](docs/team/assignments/) — Your exact directory ownership, dependencies, and implementation order.
5. **Your Module Guide(s)** in [docs/modules/](docs/modules/) — Domain models, APIs, events, security rules, and acceptance criteria.
6. **Documentation Index**: [docs/README.md](docs/README.md).

---

## Planned Technical Stack (Subject to Team Approval in ADR-001)

| Layer | Choice | Rationale |
|---|---|---|
| **Backend** | Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic | Modular monolith with strong type/schema contracts and Python AI ecosystem |
| **Database** | PostgreSQL 16 (`pgvector/pgvector:pg16`) | Relational integrity across schemas plus full-text & vector search in one DB |
| **File Storage** | Private local/S3-compatible object storage | Original PDFs/images kept outside public web paths; backend-mediated auth downloads |
| **Background Jobs** | PostgreSQL-backed `DocumentProcessingJob` + async Python worker | Avoids distributed broker complexity in MVP while isolating OCR/embedding work |
| **Frontend** | Next.js (App Router), TypeScript, Tailwind CSS | Single web app with isolated role route groups and reusable feature modules |
| **AI & Parsing** | PyMuPDF + OCR (Tesseract/PaddleOCR), Model Gateway abstraction | Schema-constrained extraction, citation verification, offline/mock CI support |
| **Deployment** | Docker Compose | Reproducible local multi-developer stack |

---

## Seven-Member Workstreams

| Member | Role | Core Ownership | Assignment |
|---|---|---|---|
| **Member 1** | Platform & Integration Lead | Shared contracts, IAM/Auth/RBAC/Consent, Orgs, Audit, Event Bus, Condition Registry, Infra, Shared Frontend Shell | [member-01-platform.md](docs/team/assignments/member-01-platform.md) |
| **Member 2** | Patient Core Backend | Patient Core, Timeline projection, Document Vault & Fact Review, Medication/Prescriptions/Dispensing data, Caregivers backend | [member-02-patient-core.md](docs/team/assignments/member-02-patient-core.md) |
| **Member 3** | Patient Frontend | Patient dashboard, timeline UI, document upload & fact confirmation UI, patient medication view, caregiver grant & caregiver portal | [member-03-patient-frontend.md](docs/team/assignments/member-03-patient-frontend.md) |
| **Member 4** | Professional Workspaces | Care Coordination backend (`CarePlan`, `CareTask`, `Appointment`, `Referral`), Workspace BFF APIs, Doctor/Clinic/Pharmacy portals | [member-04-professional-workspaces.md](docs/team/assignments/member-04-professional-workspaces.md) |
| **Member 5** | Cancer Module | Cancer backend (`cancer` schema: treatment plans, chemo cycles, sessions, symptoms, follow-ups) + `<CancerCasePanel />` UI | [member-05-cancer-module.md](docs/team/assignments/member-05-cancer-module.md) |
| **Member 6** | AI Engineering | Shared AI Infrastructure (Model Gateway, Registry, Eval), Code-based Orchestrator, Document Intelligence pipeline, RAG Q&A, AI UI widgets | [member-06-ai-engineering.md](docs/team/assignments/member-06-ai-engineering.md) |
| **Member 7** | Diabetes Module | Diabetes backend (`diabetes` schema: monitoring plans, glucose readings, trends, HbA1c, follow-ups) + `<DiabetesCasePanel />` UI | [member-07-diabetes-module.md](docs/team/assignments/member-07-diabetes-module.md) |

---

## Primary Reference

- [WaselCare_Full_System_Architecture.md](WaselCare_Full_System_Architecture.md) — Original system vision and domain specification.
- [Architecture Decision Log](docs/architecture/architecture-decisions/README.md) — Resolving ambiguities and documenting binding technical choices.
