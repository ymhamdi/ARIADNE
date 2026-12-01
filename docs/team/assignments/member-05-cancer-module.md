# Assignment: Member 5 — Cancer Module

---

## 1. Developer Mission
Build the **Cancer (Oncology)** domain module—backend schemas, oncology treatment journey, chemotherapy cycles/sessions, side-effect reporting, follow-ups, domain events, and the pluggable `<CancerCasePanel />` frontend widget—so cancer patients and their oncology care teams coordinate care seamlessly on top of the shared Patient Core without duplicating records or touching Diabetes code.

---

## 2. Exact Scope
- **Cancer Backend (`backend/app/modules/cancer/`)**:
  - `CancerCase` profile (diagnosis details as clinician-authored, stage summary, responsible oncology team).
  - `TreatmentPlan`, `ChemoCycle`, and `TreatmentSession` (planned vs actual date, facility, clinician note reference).
  - `CancerSymptomReport` (severity grade 1–5, onset, `self_reported` status).
  - `OncologyFollowUp` (next review, requested tests, pending result flag).
  - Domain event emissions (`ConditionMeasurementRecorded` tagged with `condition_case_id` and `data_category="cancer"`).
- **Cancer Frontend (`frontend/src/features/cancer/`)**:
  - `<CancerCasePanel viewerMode="patient|clinician|caregiver" />` implementing `ConditionSlotProps` (treatment journey, cycle/session tracker, side-effect logger, follow-up checklist).
- **Out of scope**: Shared `condition_registry` & `features/conditions/` slot container (Member 1), Diabetes module (Member 7), Patient Core demographics/allergies/documents/medications storage (Member 2), Patient/Doctor full page routes (Members 3–4), AI algorithms (Member 6). Also **NO** automated chemotherapy protocol selection, dose calculations, or autonomous triage!

---

## 3. Owned Files and Directories
- **Backend**:
  - `backend/app/modules/cancer/*`
- **Frontend**:
  - `frontend/src/features/cancer/*`
  - `frontend/tests/cancer/*`
- **Docs**:
  - `docs/modules/cancer/AGENT_GUIDE.md`

---

## 4. Modules Responsible For
- `cancer` (Schema: `cancer`)

---

## 5. Dependencies on Teammates
- **Depends on Member 1**: `ActorContext`, `PolicyEngine.authorize(..., categories={DataCategory.CANCER})`, `ConditionRegistryService` (register/lookup `ConditionCase(module_type="cancer")`), `AuditService`, `EventBus`, shared UI components, and `<ConditionModulesSlot />` container.
- **Depends on Member 2**: `PatientCoreService` (verify `patient_id`; project `ConditionMeasurementRecorded` events to unified `TimelineEvent`) & `MedicationCaseLink` (link oncology meds without duplicating `MedicationStatement`).
- **Depends on Member 4**: Optional `CoordinationService.create_care_task_from_followup(...)` to sync oncology follow-ups into general care tasks.
- **Consumed by Members 1, 3, 4**: Member 1's `<ConditionModulesSlot />` mounts your `<CancerCasePanel />` inside Patient (M3) and Doctor (M4) workspaces.
- **Consumed by Member 6**: `CancerServiceProtocol` read interface for permission-filtered oncology context in consultation prep/handover.

---

## 6. Interfaces You Must Implement
1. `CancerServiceProtocol` (`backend/app/modules/cancer/interfaces.py`):
   - `get_case_summary(condition_case_id) -> CancerSummaryDTO`
   - `list_upcoming_sessions(condition_case_id) -> list[TreatmentSessionDTO]`
2. **Frontend Exports (`frontend/src/features/cancer/index.ts`)**:
   - Export `<CancerCasePanel />` matching `ConditionSlotProps` (`docs/contracts/shared-schemas.md`).

---

## 7. Forbidden Changes Without Agreement
- Do NOT edit `condition_registry/`, `diabetes/`, `patient_core/`, `features/conditions/`, or `features/diabetes/`.
- Do NOT duplicate patient allergies, general medications, or PDF files inside `cancer` tables—reference `patient_id` and `document_id`.
- Do NOT implement automated clinical decisions (no chemo regimen selection, no dose calculation, no autonomous symptom triage).

---

## 8. Suggested Implementation Order
1. Implement `cancer` SQLAlchemy models (`CancerCase`, `TreatmentPlan`, `ChemoCycle`, `TreatmentSession`, `CancerSymptomReport`, `OncologyFollowUp`) and Pydantic DTOs (mocking `ConditionRegistryService` locally if needed).
2. Implement `/api/v1/condition-cases/{case_id}/cancer/*` endpoints with server-side `DataCategory.CANCER` RBAC enforcement and `ConditionMeasurementRecorded` events.
3. Implement `CancerServiceProtocol` (`interfaces.py`) and register router with Member 1 in `app/api/v1/router.py`.
4. Build `<CancerCasePanel />` UI widget with synthetic mocks (`features/cancer/mocks.ts`).
5. Connect live APIs and plug into `<ConditionModulesSlot />` during Phase 4.

---

## 9. Tests You Must Provide
- Unit tests: chemo cycle/session state transitions, symptom severity grade bounds (1–5), clinician-only `TreatmentPlan` authorship check.
- RBAC tests: patient blocked from altering `TreatmentPlan` (`403`); pharmacist blocked (`403`); caregiver without `cancer` scope blocked (`403`).
- Multi-condition compatibility test: verify `cancer` events carry `condition_case_id` and coexist cleanly on the timeline alongside Diabetes events.
- Frontend tests under `frontend/tests/cancer/` covering patient symptom logging and clinician treatment view.

---

## 10. Definition of Done
- Cancer module passes unit, RBAC, contract, and frontend tests using synthetic oncology data.
- `<CancerCasePanel />` mounts cleanly in Patient and Doctor workspaces via `ConditionSlotProps` without touching Diabetes or Core files.
- Zero automated chemo dosing or diagnostic logic anywhere in code or UI.
