# AGENT_GUIDE — Platform & IAM (`platform-iam`)

> **Primary Owner:** Member 1 (Platform & Integration Lead)  
> **Assignment:** [member-01-platform.md](../../team/assignments/member-01-platform.md)  
> **Code Path:** `backend/app/{security,shared,events,modules/organizations,modules/audit,modules/condition_registry}/`, `frontend/src/{lib,components,app/(auth),features/conditions}/` | **DB Schemas:** `iam`, `audit`, `condition_registry`

---

## 1. Module Purpose
Establish authentication, multi-organization role membership, patient care-team relationships, unified consent/access-grant enforcement, append-only auditing, shared data contracts, and the in-process event bus across WaselCare.

## 2. Problems It Solves
- Allows a single user to safely hold multiple roles (e.g., clinician at a hospital AND personal patient) with explicit server-verified active workspace headers (`X-Active-Role`, `X-Organization-Id`).
- Eliminates fragmented permission checks by unifying `PatientAccessGrant`, `CareTeamMembership`, and `ConsentRecord` in one `PolicyEngine`.
- Provides immutable auditability across all patient-data reads, writes, consent changes, and AI invocations.

## 3. Features and Submodules
- `security`: JWT auth, password hashing (`Argon2id`), `ActorContext` resolver, 5-gate `PolicyEngine`, `ConsentService`.
- `organizations`: `Organization`, `OrganizationMembership`, `CareTeamMembership`.
- `audit`: Append-only `AuditEvent` logger & patient access-history reader.
- `condition_registry`: Shared `ConditionCase` directory (`cancer`, `diabetes`) & `<ConditionModulesSlot />` UI container (`ADR-008`).
- `shared` & `events`: Canonical enums, `ProvenanceMetadata`, `ErrorResponse`, `EventBus`.

## 4. What It Owns
- PostgreSQL schemas `iam`, `audit`, and `condition_registry`.
- `PolicyEngineProtocol`, `ConsentServiceProtocol`, `OrganizationServiceProtocol`, `AuditServiceProtocol`, `ConditionRegistryServiceProtocol`, `EventBusProtocol`.
- Shared frontend `api-client`, `auth` provider, UI kit, `(auth)` login/role-switcher routes, and `features/conditions/` slot wrapper.

## 5. What It Does NOT Own
- Patient medical profiles (`patient_core`), documents (`documents`), medications (`medication`), coordination (`coordination`), specialist condition logic (`cancer` — M5, `diabetes` — M7), or AI prompts (`ai/` — M6).

## 6. Data Models and Relationships
- `User(id, email, phone, password_hash, display_name, account_status)` 1:N `OrganizationMembership(user_id, organization_id, role, status)`.
- `Organization(id, name, org_type, license_ref, city, status)`.
- `CareTeamMembership(id, patient_id, clinician_user_id, organization_id, relationship_role, start_at, end_at, status)`.
- `PatientAccessGrant(id, patient_id, grantee_user_id, grantee_org_id, grant_type, permitted_actions[], data_categories[], purpose, valid_from, valid_until, status)`.
- `ConsentRecord(id, patient_id, grant_id, actor_user_id, decision, scope_snapshot, created_at)` (append-only).
- `AuditEvent(id, actor_user_id, actor_role, organization_id, patient_id, action, resource_type, resource_id, purpose, outcome, request_id, created_at)` (append-only).

## 7. API Endpoints and Contracts
- `GET /api/v1/health`
- `POST /api/v1/auth/register`, `/login`, `/refresh`, `GET /me`
- `POST /api/v1/organizations`, `/organizations/{org_id}/memberships`
- `POST /api/v1/patients/{patient_id}/care-team`
- `POST/DELETE /api/v1/patients/{patient_id}/access-grants`
- `GET /api/v1/patients/{patient_id}/access-history`
- `GET/POST /api/v1/patients/{patient_id}/condition-cases` (`condition_registry`)

## 8. Dependencies on Other Modules
- None at Layer 0–1 (depends only on PostgreSQL & Python standard libs / FastAPI / Pydantic).

## 9. Events Produced or Consumed
- **Produces**: `ConsentRevoked` (when access grant revoked/expired), `ConditionCaseActivated` (`condition_registry`).
- **Consumes**: Optional event audit sink if domains emit audit-worthy events, plus direct synchronous calls via `AuditService.record_event`.

## 10. Expected Workflows and Sequence Diagrams
See [authorization-rbac.md](../../security/authorization-rbac.md) and [consent-and-permissions.md](../../security/consent-and-permissions.md).

## 11. AI Integration Points
- `PolicyEngine.get_allowed_categories(actor, patient_id)` is called by Member 6's `AIOrchestrator` *before* any vector search or context loading.

## 12. Security and Permissions
- Only the owning patient (or authorized admin per policy) may create/revoke `PatientAccessGrant`s.
- Invalid `X-Active-Role` / `X-Organization-Id` headers return `403 ACCESS_DENIED_ROLE`.

## 13. Testing Requirements
- Unit + integration tests for JWT lifecycle, 5-gate `PolicyEngine`, consent revocation immediacy, `AuditEvent` immutability, and cross-module boundary import checks.

## 14. Acceptance Criteria
- All 6 teammates (Members 2–7) can authenticate, switch active roles, call `PolicyEngine` & `EventBus`, register condition cases, and pass contract/RBAC CI checks.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| Shared Contracts & ADRs | Implemented | Canonical enums, schemas, errors, and EventBus in `app/shared/` & `app/events/` |
| Auth, IAM, RBAC, Orgs & Audit | Implemented | 5-gate `PolicyEngine`, immutable `AuditEvent`, `CareTeamMembership` + clinician share roster lookup verified in SQLite pytest |
| Condition Registry & Slot Wrapper | Implemented | `condition_registry` schema & `0003_condition_registry.py` (Postgres upgrade pending), API + `ConditionCaseActivated`, `ConditionRegistryAdapter`, & `frontend/src/features/conditions/` slots |
| Docker Compose, CI & Alembic | Implemented, checked | `docker compose up --build`, `alembic upgrade head` (0001 to 0006) and the demo seed ran from an empty database on 2026-12-03. CI steps pass locally. `docker compose up` does not run the migrations by itself. |
| Frontend Shell, Auth & UI Kit | Implemented | `tsc`, `eslint`, `vitest` (`2/2`), and `next build` passing |
