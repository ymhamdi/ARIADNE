# Cross-Module Integration Checklist

Track Phase 2 through Phase 5 readiness across all seven workstreams. Every integration point must be verified with synthetic test data before marking **Integrated**.

---

## 1. Phase 2 — Platform Foundation Gate (Member 1)

- [ ] Git repo pushed on `ariadne/dev`; CI lint/test workflow verification pending remote Actions run
- [ ] `docker-compose.yml` brings up `pgvector/pgvector:pg16`, FastAPI backend, async worker, and Next.js frontend *(`docker-compose.yml` created; live container verification pending Docker Desktop on host)*
- [ ] Alembic creates all isolated PostgreSQL schemas (`iam`, `audit`, `patient_core`, `documents`, `medication`, `caregivers`, `coordination`, `condition_registry`, `cancer`, `diabetes`, `ai_assistant`) *(`0001` & `0002` verified against Docker Postgres; `0003_condition_registry.py` created, pending `alembic upgrade head` in Docker)*
- [x] `POST /api/v1/auth/register`, `login`, `refresh`, `me` passing with JWT + active role/org context headers *(verified in-memory SQLite pytest)*
- [x] `PolicyEngine.authorize(...)` 5-gate check + `AuditEvent` append-only logger passing RBAC tests *(verified in-memory SQLite pytest)*
- [x] `backend/app/shared/` canonical enums, DTOs, pagination, and `ErrorResponse` handler active
- [x] `frontend/src/lib/api-client/` + `(auth)` login & role-switcher shell ready *(`tsc`, `eslint`, `vitest`, and `next build` passing)*

---

## 2. Phase 3 & 4 — Module & Cross-Module Integration Gates

| Integration Pair | Workflow Tested | Verification Criteria | Status |
|---|---|---|---|
| **M1 <-> M2** | Patient registration & provisional claiming | `User` links cleanly to `Patient` + `PatientProfile`; `AuditEvent` written; `PolicyEngine` owner lookup live | Integrated (`patient_core`, SQLite pytest) |
| **M2 <-> M6** | Document upload -> OCR/Extraction -> Fact Review | Upload triggers `DocumentUploaded`; worker reads bytes & writes `ai_extracted` facts; patient confirmation promotes fact | In Progress (`ai` worker tested with M6 mocks; M2 `documents` pending) |
| **M2 <-> M3** | Patient Dashboard, Timeline, Document Review UI | Patient views real timeline, uploads PDF, confirms extracted allergies/meds | Not Started (M3 pending) |
| **M2 <-> M4** | Doctor Consultation & Prescribing + Pharmacy Dispensing | Clinical notes, live doctor roster (`CareTeamDirectoryAdapter`), `PatientCore` brief, `CareTask` -> timeline & `ConditionRegistryAdapter` wired; `medication` mocked | Partial (`PatientCore` & roster live; `medication` mocked) |
| **M4 <-> M3** | Care Plans, Tasks, Appointments & Reminders | Doctor creates `CareTask`; Patient sees task on dashboard and marks status; overdue flags show `status_unknown` | Backend & Pro UI Ready (M3 patient UI pending) |
| **M2/M3 <-> M1** | Caregiver Invitation & Revocation | Patient grant scoping (`PolicyEngine`) & revocation verified on backend; M2 `caregivers` invites & M3 UI pending | RBAC Verified (`caregivers` / M3 pending) |
| **M5/M7 <-> M1/M2/M3/M4** | Multi-condition patient (Cancer + Diabetes) | Same `patient_id` activates `cancer` (M5) + `diabetes` (M7) via `condition_registry` (M1); glucose readings & chemo sessions appear on unified `TimelineEvent` and pluggable UI slots | Registry & Slots Ready (M5/M7 pending) |
| **M6 <-> M1/M2/M5/M7** | Permission-filtered RAG Q&A & Handover Draft | Pharmacist gets 403 on patient core/coordination/AI; authorized Patient/Doctor gets cited draft (`ai_status: draft`) | Integrated (`patient_core` + `coordination` live; Docs/Meds/M5/M7 mocked) |

---

## 3. Phase 5 — End-to-End Critical Workflows Gate

All 8 mandatory workflows from project kickoff must pass end-to-end with synthetic data (e.g., synthetic persona *Sarah Benali*):
1. [ ] Patient registration and profile creation
2. [ ] Uploading and processing a medical document
3. [ ] Doctor reviewing an authorized patient profile
4. [ ] Creating and following up on a consultation
5. [ ] Recording prescription dispensing (partial & full)
6. [ ] A patient with both cancer and diabetes sharing one timeline & meds
7. [ ] A patient granting and revoking caregiver access
8. [ ] An AI workflow returning traceable, validated draft information
