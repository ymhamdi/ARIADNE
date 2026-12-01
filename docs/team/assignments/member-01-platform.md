# Assignment: Member 1 — Platform & Integration Lead

---

## 1. Developer Mission
Establish the rock-solid modular monolith foundation, shared data/API contracts, identity & access control engine (`IAM`, `RBAC`, `Consent`, `Organizations`, `Audit`), internal event bus, shared `condition_registry`, frontend auth/UI shell, and local DevOps/CI pipeline so all six teammates can build independently in parallel without collisions or security gaps.

---

## 2. Exact Scope
- Backend platform skeleton (`main.py`, `core/`, `shared/`, `events/`, `api/v1/router.py`, `alembic/`).
- Identity, authentication, organization memberships, care-team relationships, unified `PatientAccessGrant` + `ConsentRecord` engine, and append-only `AuditEvent` service.
- Shared `condition_registry` (`ConditionCase` directory mapping `patient_id -> active modules`) so Cancer (Member 5) and Diabetes (Member 7) never share or collide on one table/module.
- Shared frontend foundation (`lib/api-client`, `lib/auth`, `components/ui`, `components/layout`, `(auth)` pages, and `features/conditions/` shared slot container).
- Docker Compose (`postgres:pgvector`, `backend`, `worker`, `frontend`), `.env.example`, CI linting/testing, and synthetic seed orchestrator harness.
- **Out of scope**: Clinical patient core tables (Member 2), patient/doctor/pharmacy feature UIs (Members 3–4), cancer logic/UI (Member 5), AI extraction/RAG (Member 6), diabetes logic/UI (Member 7), Insurance/Claims (deferred).

---

## 3. Owned Files and Directories
- **Root / Infra**: `docker-compose.yml`, `.env.example`, `.github/workflows/*`, `AGENTS.md`, `CONTRIBUTING.md`, `TEAM_WORKFLOW.md`
- **Docs**: `docs/architecture/*`, `docs/contracts/*`, `docs/security/*`, `docs/team/*`, `docs/workflows/*`, `docs/modules/platform-iam/AGENT_GUIDE.md`
- **Backend**:
  - `backend/pyproject.toml`, `backend/Dockerfile`, `backend/alembic.ini`, `backend/alembic/*`
  - `backend/app/main.py`, `backend/app/core/*`, `backend/app/shared/*`, `backend/app/events/*`, `backend/app/security/*`, `backend/app/api/v1/router.py`
  - `backend/app/modules/organizations/*`, `backend/app/modules/audit/*`, `backend/app/modules/condition_registry/*`
  - `backend/tests/architecture/*`, `backend/tests/contracts/*`, `backend/tests/security/*`, `backend/tests/integration/*`
- **Frontend**:
  - `frontend/package.json`, `frontend/tsconfig.json`, `frontend/next.config.*`, `frontend/tailwind.config.*`, `frontend/Dockerfile`
  - `frontend/src/app/layout.tsx`, `frontend/src/app/page.tsx`, `frontend/src/app/(auth)/*`
  - `frontend/src/lib/*`, `frontend/src/components/*`, `frontend/src/features/conditions/*`

---

## 4. Modules Responsible For
- `security` (Authentication, Policy Engine, Access Grants & Consent)
- `organizations` (Clinics, Hospitals, Pharmacies, Labs, Memberships, Care Teams)
- `audit` (Append-only access & mutation logging)
- `condition_registry` (Shared Condition Case registry & frontend `<ConditionModulesSlot />` container)
- `shared` & `events` (Base contracts, enums, error envelope, in-process event bus)
- `platform-iam` (`docs/modules/platform-iam/AGENT_GUIDE.md`)

---

## 5. Dependencies on Teammates
- **None to start Phase 2** (you unblock everyone else!).
- Coordinates with **Members 2, 4, 5, 6, 7** when registering module routers in `api/v1/router.py`, merging Alembic migration heads, and reviewing Contract Change Proposals.
- Coordinates with **Members 3, 4, 5, 6, 7** on shared frontend UI primitives, condition slot contracts, and API client typed hooks.

---

## 6. Interfaces You Must Implement
1. `PolicyEngineProtocol` (`app/security/interfaces.py`):
   - `get_actor_context(token, headers) -> ActorContext`
   - `authorize(actor, patient_id, action, categories, purpose) -> PermissionDecision`
   - `get_allowed_categories(actor, patient_id) -> set[DataCategory]` (critical for Member 6 RAG pre-filtering!)
2. `ConsentServiceProtocol` (`app/security/interfaces.py`):
   - `create_grant(...) -> GrantDTO`
   - `revoke_grant(patient_id, grant_id, actor) -> None` (emits `ConsentRevoked`)
3. `OrganizationServiceProtocol` (`app/modules/organizations/interfaces.py`):
   - `verify_care_team_membership(...)`, `get_organization_summary(...)`
4. `AuditServiceProtocol` (`app/modules/audit/interfaces.py`):
   - `record_event(...) -> UUID`
5. `EventBusProtocol` (`app/events/bus.py`):
   - `publish(event: DomainEvent)`, `subscribe(event_name, handler)`
6. `ConditionRegistryServiceProtocol` (`app/modules/condition_registry/interfaces.py`):
   - `list_active_cases(patient_id) -> list[ConditionCaseDTO]`
   - `get_case(condition_case_id) -> ConditionCaseDTO`
   - `activate_case(patient_id, module_type, lead_clinician_id, ...) -> ConditionCaseDTO` (emits `ConditionCaseActivated`)

---

## 7. Forbidden Changes Without Agreement
- Do NOT edit domain tables or business logic inside `patient_core`, `documents`, `medication`, `coordination`, `cancer`, `diabetes`, or `ai/`.
- Do NOT change `docs/contracts/` schemas/endpoints unilaterally after Phase 2 freeze without notifying affected members via PR.

---

## 8. Suggested Implementation Order
1. Initialize Git (`main`, `develop`), repo config, `docker-compose.yml`, and PostgreSQL `pgvector` schema bootstrap.
2. Implement `app/shared/` (enums, UUID/timestamp mixins, pagination, `ErrorResponse` exception handlers) and `app/events/` bus.
3. Implement `app/security/` (`User`, JWT auth, context headers, `PatientAccessGrant`, `ConsentRecord`, `PolicyEngine`) + `organizations/` + `audit/`.
4. Scaffold `frontend/` Next.js app shell, Tailwind UI primitives (`Badge`, `Card`, `Button`, `Alert`, `ProvenanceBadge`), `api-client`, and `(auth)` login + workspace switcher.
5. Add automated boundary test (`test_module_boundaries.py`), contract test harness, and wire Phase 4 integration tests.

---

## 9. Tests You Must Provide
- Unit tests for JWT issue/refresh/expiry and active role-context header validation.
- 5-gate `PolicyEngine` test suite (care team valid, expired grant, revoked grant, wrong category, cross-patient access -> 403).
- Append-only `AuditEvent` verification tests and `ConsentRecord` immutability tests.
- Architecture test preventing cross-module ORM imports (`test_module_boundaries.py`).
- Health & contract smoke tests in CI.

---

## 10. Definition of Done
- `docker compose up` boots DB + backend + worker + frontend cleanly.
- Members 2–7 can branch off `develop`, import `app/shared/` & `PolicyEngine` dependencies, run migrations, and log into `(auth)` with synthetic accounts.
- All Phase 2 and Phase 4 integration gates in [integration-checklist.md](../integration-checklist.md) pass.
