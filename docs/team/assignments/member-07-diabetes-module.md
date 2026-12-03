# Assignment: Member 7 — Diabetes Module

---

## 1. Developer Mission
Build the **Diabetes (Glycemic & Metabolic)** domain module—backend schemas, monitoring plans, blood glucose logging with deterministic unit normalization and trend calculations, HbA1c lab history, diabetes follow-ups, domain events, and the pluggable `<DiabetesCasePanel />` frontend widget—so diabetic patients (including multi-condition patients) track glycemic context seamlessly without duplicating core records or touching Cancer code.

---

## 2. Exact Scope
- **Diabetes Backend (`backend/app/modules/diabetes/`)**:
  - `DiabetesCase` profile (diabetes type, diagnosis date, clinician-defined target fasting range).
  - `DiabetesMonitoringPlan` (clinician-authored measurement schedule and instructions).
  - `GlucoseReading` ingestion (`mg/dL` <-> `mmol/L` normalization, meal/fasting context, source/device, `self_reported` status) + deterministic 7/14/30-day trend statistics.
  - `HbA1cRecord` linking back to source `document_id` or Patient Core `observation_id`.
  - `DiabetesSymptomReport` & `DiabetesFollowUp`.
  - Domain event emissions (`ConditionMeasurementRecorded` tagged with `condition_case_id` and `data_category="diabetes"`).
- **Diabetes Frontend (`frontend/src/features/diabetes/`)**:
  - `<DiabetesCasePanel viewerMode="patient|clinician|caregiver" />` implementing `ConditionSlotProps` (quick glucose logger, glucose trend chart, HbA1c history, clinician target range & monitoring plan editor).
- **Out of scope**: Shared `condition_registry` & `features/conditions/` slot container (Member 1), Cancer module (Member 5), Patient Core demographics/allergies/documents/medications storage (Member 2), Patient/Doctor full page routes (Members 3–4), AI algorithms (Member 6). Also **NO** automated insulin or medication dose adjustment recommendations!

---

## 3. Owned Files and Directories
- **Backend**:
  - `backend/app/modules/diabetes/*`
- **Frontend**:
  - `frontend/src/features/diabetes/*`
  - `frontend/tests/diabetes/*`
- **Docs**:
  - `docs/modules/diabetes/AGENT_GUIDE.md`

---

## 4. Modules Responsible For
- `diabetes` (Schema: `diabetes`)

---

## 5. Dependencies on Teammates
- **Depends on Member 1**: `ActorContext`, `PolicyEngine.authorize(..., categories={DataCategory.DIABETES})`, `ConditionRegistryService` (register/lookup `ConditionCase(module_type="diabetes")`), `AuditService`, `EventBus`, shared UI components, and `<ConditionModulesSlot />` container.
- **Depends on Member 2**: `PatientCoreService` (verify `patient_id`; project `ConditionMeasurementRecorded` events to unified `TimelineEvent`) & `MedicationCaseLink` (link metformin/insulin statements without duplicating `MedicationStatement`).
- **Depends on Member 4**: Optional `CoordinationService.create_care_task_from_followup(...)` to sync diabetes follow-ups into general care tasks.
- **Consumed by Members 1, 3, 4**: Member 1's `<ConditionModulesSlot />` mounts your `<DiabetesCasePanel />` inside Patient (M3) and Doctor (M4) workspaces.
- **Consumed by Member 6**: `DiabetesServiceProtocol` read interface for permission-filtered glycemic trend summaries in consultation prep/handover.

---

## 6. Interfaces You Must Implement
1. `DiabetesServiceProtocol` (`backend/app/modules/diabetes/interfaces.py`):
   - `get_case_summary(condition_case_id) -> DiabetesSummaryDTO`
   - `compute_glucose_trends(condition_case_id, days=14) -> GlucoseTrendStatsDTO`
2. **Frontend Exports (`frontend/src/features/diabetes/index.ts`)**:
   - Export `<DiabetesCasePanel />` matching `ConditionSlotProps` (`docs/contracts/shared-schemas.md`).

---

## 7. Forbidden Changes Without Agreement
- Do NOT edit `condition_registry/`, `cancer/`, `patient_core/`, `features/conditions/`, or `features/cancer/`.
- Do NOT duplicate patient allergies, general medications, or PDF files inside `diabetes` tables—reference `patient_id` and `document_id`.
- Do NOT implement automated insulin or medication dose calculations/adjustments.

---

## 8. Suggested Implementation Order
1. Implement `diabetes` SQLAlchemy models (`DiabetesCase`, `DiabetesMonitoringPlan`, `GlucoseReading`, `HbA1cRecord`, `DiabetesSymptomReport`, `DiabetesFollowUp`) and Pydantic DTOs (mocking `ConditionRegistryService` locally if needed).
2. Implement unit conversion (`mmol/L` <-> `mg/dL`), deterministic trend calculator, `/api/v1/condition-cases/{case_id}/diabetes/*` endpoints, RBAC checks (`DataCategory.DIABETES`), and `ConditionMeasurementRecorded` events.
3. Implement `DiabetesServiceProtocol` (`interfaces.py`) and register router with Member 1 in `app/api/v1/router.py`.
4. Build `<DiabetesCasePanel />` UI widget (glucose quick-log, chart, HbA1c table) with synthetic mocks (`features/diabetes/mocks.ts`).
5. Connect live APIs and plug into `<ConditionModulesSlot />` during Phase 4.

---

## 9. Tests You Must Provide
- Unit tests: `mmol/L <-> mg/dL` conversion accuracy, physiological bounds (`> 0`), 14-day trend calculation on empty/single/multiple readings.
- RBAC tests: patient blocked from modifying clinician target ranges (`403`); pharmacist blocked (`403`); caregiver without `diabetes` scope blocked (`403`).
- Multi-condition compatibility test: verify `diabetes` events carry `condition_case_id` and coexist cleanly on the timeline alongside Cancer events.
- Frontend tests under `frontend/tests/diabetes/` covering glucose logging and chart/trend rendering.

---

## 10. Definition of Done
- Diabetes module passes unit, RBAC, contract, and frontend tests using synthetic glycemic data.
- `<DiabetesCasePanel />` mounts cleanly in Patient and Doctor workspaces via `ConditionSlotProps` without touching Cancer or Core files.
- Zero automated insulin or medication dosing logic anywhere in code or UI.
