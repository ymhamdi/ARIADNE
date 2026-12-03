# AGENT_GUIDE — Care Coordination (`care-coordination`)

> **Primary Owner:** Member 4 (Professional Workspaces)  
> **Assignment:** [member-04-professional-workspaces.md](../../team/assignments/member-04-professional-workspaces.md)  
> **Code Path:** `backend/app/modules/coordination/`, `frontend/src/features/care-coordination/` | **DB Schema:** `coordination`

---

## 1. Module Purpose
Ensure critical post-visit, post-discharge, referral, and testing steps do not fall through the cracks by maintaining clinician-approved care plans, assigned care tasks with due dates, appointments, specialist referrals, and non-judgmental follow-up status tracking.

## 2. Problems It Solves
- Turns unstructured discharge or consultation instructions into trackable actions with clear owners.
- Tracks external lab/test orders and specialist referrals from creation to completion.
- Flags overdue items safely as `"follow-up status unknown / action may be pending"` without assuming patient non-compliance.

## 3. Features and Submodules
- `care_plans`: `CarePlan` (general or linked to `condition_case_id`).
- `tasks`: `CareTask` lifecycle (`pending`, `in_progress`, `completed`, `status_unknown`, `cancelled`) + overdue evaluator.
- `scheduling`: `Appointment` (in-person / telehealth) & `Referral`.
- `orders_notifications`: `TestOrderReference` (links to result `document_id` when uploaded) & `Notification` reminder queue.

## 4. What It Owns
- PostgreSQL schema `coordination` and all 6 tables above.
- `CoordinationServiceProtocol` (`interfaces.py`).
- REST endpoints for care plans, tasks, appointments, and referrals.
- Reusable `features/care-coordination/` task/referral board UI components.

## 5. What It Does NOT Own
- Patient demographics, allergies, or clinical notes (`patient_core`).
- Cancer chemo session schedules (`cancer`) or Diabetes measurement plans (`diabetes`), though condition follow-ups can create linked `CareTask`s via interface.
- Lab system order execution (`TestOrderReference` is a coordination pointer only).

## 6. Data Models and Relationships
- `CarePlan(id, patient_id, author_user_id, organization_id, condition_case_id, goal_summary, status, start_date, review_date)` 1:N `CareTask(...)`.
- `Appointment(id, patient_id, organization_id, clinician_user_id, condition_case_id, start_at, channel, location, status)`.
- `Referral(id, patient_id, referring_clinician_id, target_specialty, destination_org_id, reason, status, created_at)`.
- `TestOrderReference(id, patient_id, requested_by_user_id, test_name, requested_at, status, result_document_id)`.
- `Notification(id, recipient_user_id, channel, template_key, payload_json, scheduled_at, delivery_status)`.

## 7. API Endpoints and Contracts
- `GET/POST /api/v1/patients/{patient_id}/care-plans`
- `GET/POST /api/v1/patients/{patient_id}/care-tasks` & `PATCH /api/v1/care-tasks/{task_id}`
- `GET/POST /api/v1/patients/{patient_id}/appointments`
- `GET/POST /api/v1/patients/{patient_id}/referrals`

## 8. Dependencies on Other Modules
- **Member 1**: `PolicyEngine`, `AuditService`, `EventBus`.
- **Member 2**: `PatientCoreService` (patient existence check, timeline projection via events) & `DocumentVaultService` (link `result_document_id`).
- **Members 5 & 7**: Receive Cancer (M5) and Diabetes (M7) follow-up task requests via `CoordinationServiceProtocol`.

## 9. Events Produced or Consumed
- **Produces**: `CareTaskCreated` (projected onto `patient_core.timeline_events` + triggers reminder).
- **Consumes**: `FactConfirmed` (a confirmed follow-up instruction becomes one care task, never with a guessed due date), `DocumentProcessingFailed` (surfaces non-blocking manual check notification).

## 10. Expected Workflows and Sequence Diagrams
```mermaid
sequenceDiagram
    participant D as Clinician
    participant COORD as Care Coordination (M4)
    participant BUS as EventBus (M1)
    participant PC as Timeline (M2)
    D->>COORD: POST /patients/{id}/care-tasks (due_at, assigned_to)
    COORD->>BUS: Emit CareTaskCreated
    BUS->>PC: Append TimelineEvent(category="care_tasks")
```

## 11. AI Integration Points
- Exposes open `CareTask` & overdue `status_unknown` lists to Member 6's `consult_prep` and `coordination_flags` pipelines.
- AI can *suggest* draft tasks from a discharge document, which only become `CareTask` rows after human confirmation.

## 12. Security and Permissions
- Assigned clinicians & clinic staff create/manage plans & appointments; patients view & update completion status on own tasks; caregivers act only when `manage_reminders` / `care_tasks` is granted; pharmacists get `403`.

## 13. Testing Requirements
- Unit tests: overdue detection transitions `pending -> status_unknown` (never `"non_compliant"`), `CareTaskCreated` event payload validation.
- RBAC tests: caregiver without `care_tasks` grant rejected (`403`); pharmacist rejected (`403`).

## 14. Acceptance Criteria
- Discharge follow-ups turn into assigned `CareTask`s visible in both Doctor and Patient workspaces and projected onto the unified timeline.

## 15. Current Implementation Status

First built on `feat/m4-youssef-care-coordination`; all Member 4 branches were merged into `dev` by Member 1 on 2026-12-02. Later rows name the branch that changed them.

| Component | Status | Evidence / notes |
|---|---|---|
| `coordination` models (6 tables) | Implemented, migrated | `backend/app/modules/coordination/models.py`; Alembic `0002_phase3_core_coord_ai` (Member 1). Tests run on SQLite. |
| REST: care plans, care tasks (+ `PATCH`), appointments, referrals | Implemented, tested, mounted | `router.py`, included in `app/api/v1/router.py` on `dev`. |
| `CoordinationServiceProtocol` | Implemented, tested | `list_patient_care_tasks`, `list_open_tasks` (Member 6 feed, branch `feat/m4-youssef-ai-open-tasks`), idempotent `create_care_task_from_followup`, `detect_overdue_tasks`, `list_upcoming_appointments`, `record_test_result`. |
| Overdue → `status_unknown` | Implemented, tested | System-only status, audited (`care_task.flag_status_unknown`), never "missed"/"non-compliant"; re-opening needs a new future `due_at`. |
| `CareTaskCreated` event | Implemented, tested | Payload = contract identifiers only (no title/description). |
| Confirmed document follow-ups | Implemented, tested | `FactConfirmed` with category `care_tasks` creates one task per fact (`source_module = document_fact`), authored by the person who confirmed it, with no due date. `CareTaskCreated` is not published for it: the timeline shows that event as clinician-verified and already lists the confirmed fact. 6 tests in `test_document_follow_ups.py`. |
| Reminder queue (`Notification`) | Implemented, tested (queue only) | Queued 24 h before `due_at`, cancelled on completion, moved on reschedule. When a task becomes `status_unknown` (branch `feat/m4-youssef-coordination-notifications`): the stale reminder is cancelled, the authoring clinician gets `care_task_status_unknown`, the patient (if they have a login) gets `care_task_confirm_outcome` — once per flag. `sweep_overdue_tasks()` flags all patients; `python -m app.modules.coordination.jobs --once` (or `--interval 3600`) runs it from a scheduler (branch `feat/m4-youssef-overdue-sweep-job`, 3 tests in `test_jobs.py`). `DocumentProcessingFailed` → `document_needs_manual_review` for the uploader (idempotent). Templates and their safe wording live in `coordination/notifications.py`. **No delivery worker** yet. 5 tests in `test_notifications.py`. |
| Test orders (`TestOrderReference`) | Service-level only | Creating an order also creates a `lab_test` task; `record_test_result` closes it. No REST endpoint (contract proposal below). |
| Patient Core dependency | Real | `coordination/adapters.py::PatientCoreAdapter` over Member 2's `PatientCoreService` (see the integration section below). `coordination/mocks.py` remains for unit tests only. |
| Reusable task board UI (`features/care-coordination`) | Implemented, tested with mock adapter | `<CareTaskBoard />`, `<CareTaskForm />`, live + mock API adapters. `vitest` 8 tests in `tests/professional/CareTaskBoard.test.tsx`. |
| Care plan & referral UI (`<CarePlanPanel />`, `<ReferralPanel />`) | Implemented, tested with mock adapter (branch `feat/m4-youssef-care-plans-referrals-ui`) | Read-only for patients/caregivers (`canCreate={false}`); clinicians create plans (optionally linked to a visible condition record, review date not in the past) and referrals (optional tracked follow-up → linked `referral_follow_up` task). Mounted in the doctor workspace "Plans & referrals" tab; new plans become selectable in the task form. `vitest` 6 tests in `tests/professional/CarePlansReferrals.test.tsx`. |

### Access rules as implemented

| Action | Clinician (in scope) | Clinic staff | Patient (self) | Caregiver | Pharmacist |
|---|---|---|---|---|---|
| Create plan / task / referral | ✅ needs `care_tasks` | 403 role | 403 role | 403 role | 403 role |
| Read plans / tasks / referrals | ✅ | 403 scope | ✅ | `care_tasks` + `view_care_tasks` | 403 scope |
| Update task status | any non-system status | 403 role | `in_progress` / `completed` only | same as patient, needs `manage_care_tasks` | 403 role |
| Re-schedule a task (`due_at`) | ✅ | — | 403 | 403 | — |
| Create appointment | ✅ needs `appointments` | ✅ needs `appointments` | 403 role | 403 role | 403 role |
| Read appointments | ✅ | ✅ | ✅ | `appointments` + `view_appointments` | 403 scope |

### Hand-offs for Member 1 (files owned by Member 1)
1. ~~Mount the router~~ — done on `dev` (`app/api/v1/router.py`).
2. ~~Alembic revision for the `coordination` schema~~ — done (`0002_phase3_core_coord_ai`).
3. **Open.** Caregiver action vocabulary used by this module: `view_care_tasks`, `manage_care_tasks`, `view_appointments`. Member 3's caregiver UI already sends these (their open question A2), but `consent-and-permissions.md` / ADR-003 still list `view_appointments` + `manage_reminders`. Please make the docs match.
4. ~~Register `register_coordination_event_handlers(bus)` at start-up~~ — done (`app/main.py`).
5. **Open.** Run the overdue sweep on a schedule: add a service to `docker-compose.yml` with `command: python -m app.modules.coordination.jobs --interval 3600` (same image and env as the backend), or call `app.modules.coordination.jobs.run_overdue_sweep()` from the worker loop.

### Contract change proposals
- `GET/POST /api/v1/patients/{patient_id}/test-orders` and `POST /api/v1/test-orders/{id}/result` (service methods exist; REST waits for agreement).
- `PATCH /api/v1/appointments/{id}` and `PATCH /api/v1/referrals/{id}` for status changes (confirm / complete / cancel).

### Integration with Member 2's `patient_core` — branch `feat/m4-youssef-patient-core-adapters` (2026-12-02)

This branch merges Member 2's `PatientCoreBackend` and replaces the Patient Core mocks with real adapters. **Merge it only after `PatientCoreBackend` is on `dev`.**

| What | Status | Evidence |
|---|---|---|
| `coordination/adapters.py::PatientCoreAdapter` | Real | `patient_exists`, owner `user_id` via `PatientCoreServiceProtocol`. |
| PolicyEngine owner lookup | Real | `get_coordination_policy_engine` resolves "who owns this patient" through the same port, so `patient_id != user_id` works (patients reach their own tasks; strangers get 403). |
| `workspaces/adapters.py::PatientCoreDirectoryAdapter` | Real | Doctor brief profile, allergies (with Member 2 provenance) and timeline come from `patient_core`; `mock_sections` no longer lists them. |
| `CareTaskCreated` → Member 2 timeline | Tested | Their `register_patient_core_event_handlers` projects the task; it shows up in the doctor brief's recent timeline. |
| Tests | `test_patient_core_integration.py` 3 passed; all Member 4 suites 79 passed | Patients created through `PatientCoreService` (real identity mapping), provisional patient gets no reminder. |

**For Member 2 (resolved):** the FastAPI 0.165 ContextVar failure in `bind_patient_core_event_session` was fixed on `dev` by Member 1 (`7278fd9`); all `tests/patient_core` tests pass there.

**For Member 1:** `core.dependencies.get_policy_engine` now resolves owners through `PatientCoreService` too, but falls back to `patient_id` when Patient Core has no record. Coordination and workspaces keep `get_coordination_policy_engine`, where an unknown patient has no owner, so nobody can act as the "owner" of a record that does not exist. Worth aligning the core resolver to the same rule; then this module can use `get_policy_engine`. `register_patient_core_event_handlers(bus)` is now called at start-up (`app/main.py`).

### Member 6 (AI) integration — branch `feat/m4-youssef-ai-open-tasks` (2026-12-03)

Member 6's consultation prep and coordination flags call `CoordinationServiceProtocol.list_open_tasks(patient_id, *, allowed_categories, actor)`. On `dev` that call still goes to their `MockCoordinationService`, because `get_ai_orchestrator` passes no `coordination_service`.

| What | Status | Evidence |
|---|---|---|
| `list_open_tasks` + `CareTaskSummaryDTO` | Implemented, tested | Same field names as Member 6's mirror DTO. Open = `pending`, `in_progress`, `status_unknown`; overdue tasks are flagged first. Empty without `care_tasks` in `allowed_categories`, always empty for a pharmacist. Audited as `care_task.list_open`. |
| Member 6 flags on real tasks | Tested | `test_ai_open_tasks.py` runs `detect_coordination_flags_for_patient` on a real overdue task and gets one `status_unknown` flag needing human review. |

**For Member 6 / Member 1 (wiring, files they own):**
1. In `app/ai/adapters/interfaces.py`, replace the mirror `CoordinationServiceProtocol` / `CareTaskSummaryDTO` with `from app.modules.coordination.interfaces import CoordinationServiceProtocol` and `from app.modules.coordination.schemas import CareTaskSummaryDTO` (or keep the mirror and convert with `CareTaskSummaryDTO.model_validate(task.model_dump())`, as `_MemberSixPort` does in the test).
2. In `app/ai/router.py::get_ai_orchestrator`, add `coordination_service: CoordinationService = Depends(get_coordination_service)` and pass it to `AIOrchestratorService(...)`.
