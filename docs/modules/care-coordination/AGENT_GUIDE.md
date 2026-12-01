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
- **Consumes**: `FactConfirmed` (optional: allows clinician/patient UI to create follow-up tasks from confirmed discharge recommendations), `DocumentProcessingFailed` (surfaces non-blocking manual check notification).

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
| Component | Status | Notes |
|---|---|---|
| Coordination Models & APIs | Not Started | Planned Phase 3 |
| Reusable Task Board UI | Not Started | Planned Phase 3 |
