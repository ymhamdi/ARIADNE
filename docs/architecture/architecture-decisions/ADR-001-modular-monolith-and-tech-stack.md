# ADR-001: Modular Monolith, Tech Stack & Toolchain Baseline

- **Status**: Proposed (Pending Team Alignment at Phase 2 Kickoff)
- **Owner**: Member 1 (Platform & Integration Lead)
- **Date**: 2026-12-01

## Context

`WaselCare_Full_System_Architecture.md` recommends a modular monolith with Next.js + TypeScript, FastAPI, PostgreSQL + pgvector, private object storage, and Docker Compose, while leaving Redis/workers optional and mentioning multiple frontend portals ("Next.js web app", "PWA", "Role-based portals"). Phase 0 inspection also showed that `git`, `docker`, and `pnpm` are currently missing from the local host shell PATH (`python` 3.10, `node`, and `npm` are present).

## Decision

1. **Backend Architecture**: Single **FastAPI modular monolith** (`backend/app/`) with isolated domain packages under `app/modules/` and `app/ai/`. No microservices or distributed message brokers in Phases 2–5.
2. **Database**: Single **PostgreSQL 16** container using the **`pgvector/pgvector:pg16`** Docker image so `pgvector` and full-text search are available without adding a separate vector DB container.
3. **Frontend Architecture**: **One unified Next.js (App Router) + TypeScript + Tailwind CSS repository** (`frontend/`) organized by Next.js route groups (`(auth)`, `(patient)`, `(caregiver)`, `(doctor)`, `(clinic)`, `(pharmacy)`) and isolated `src/features/*` packages.
4. **JavaScript Package Manager**: Standardize on **`npm`** (`package-lock.json`) unless the team explicitly standardizes on installing `pnpm` across all seven workstations. (`npm` is already installed on the inspected environment.)
5. **Local Orchestration**: Provide `docker-compose.yml` (`postgres`, `backend`, `worker`, `frontend`, optional `minio` with local private disk fallback) plus documented native local run commands (`uvicorn` + `npm run dev`) for teammates without Docker Desktop.
6. **File Storage Adapter**: Implement an abstract `ObjectStorageProtocol` in `documents` supporting **private local disk volume** by default for hackathon speed and **S3/MinIO** via configuration, with zero public static file serving.

## Consequences

- **Positive**: Fast onboarding for 7 developers, single CI pipeline, shared UI design system, transactional consistency, zero network serialization overhead between domain modules.
- **Trade-offs**: Strict boundary discipline (enforced by tests and code review) is required so the monolith does not degrade into spaghetti imports.
- **Action Required**: Team confirms `npm` vs `pnpm`, LLM provider choice, and whether `git` + Docker Desktop are installed on all seven machines before Phase 2.
