# AGENT_GUIDE — Diabetes Module (`diabetes`)

> **Primary Owner:** Member 7 (Diabetes Module)  
> **Assignment:** [member-07-diabetes-module.md](../../team/assignments/member-07-diabetes-module.md)  
> **Code Path:** `backend/app/modules/diabetes/`, `frontend/src/features/diabetes/` | **DB Schema:** `diabetes`

---

## 1. Module Purpose
Provide diabetes-specific longitudinal monitoring attached to the shared Patient Core: diabetes profile, clinician-defined monitoring schedules and target ranges, structured glucose readings with meal context and trend summaries, HbA1c lab history, and follow-ups.

## 2. Problems It Solves
- Captures glycemic context (fasting vs post-meal, unit normalization, time-window trends) without overloading generic Patient Core observations.
- Coexists seamlessly with Cancer or other conditions on one unified patient profile and timeline (`Scenario A`).

## 3. Features and Submodules
- `profile`: `DiabetesCase` (type, diagnosis date, clinician-defined target range) & `DiabetesMonitoringPlan`.
- `glucose`: `GlucoseReading` ingestion (`mg/dL` or `mmol/L` normalized), deterministic trend stats (7/14/30-day min/max/avg/in-range count).
- `labs`: `HbA1cRecord` linking back to source `document_id` or Core `observation_id`.
- `symptoms_followups`: `DiabetesSymptomReport`, `DiabetesFollowUp`.
- `frontend/src/features/diabetes/`: `<DiabetesCasePanel viewerMode="patient|clinician" />` with glucose chart & quick-log form.

## 4. What It Owns
- `diabetes` PostgreSQL schema and tables.
- `DiabetesServiceProtocol` (`diabetes/interfaces.py`).
- REST endpoints under `/api/v1/condition-cases/{case_id}/diabetes/*`.
- Frontend components under `frontend/src/features/diabetes/`.

## 5. What It Does NOT Own
- Shared `condition_registry` & `features/conditions/` slot container (Member 1).
- Cancer module (`cancer/` — Member 5).
- Insulin prescribing, prescription dispensing (`medication/`), or automated insulin dose adjustment (STRICTLY FORBIDDEN).
- Shared allergies, documents, or patient demographics (`patient_core/`, `documents/`).

## 6. Data Models and Relationships
- `DiabetesCase(condition_case_id, patient_id, diabetes_type, diagnosis_date, target_fasting_min, target_fasting_max)`.
- `DiabetesMonitoringPlan(id, condition_case_id, frequency_instructions, defined_by_clinician_id, updated_at)`.
- `GlucoseReading(id, condition_case_id, patient_id, value_mg_dl, original_value, original_unit, measured_at, context, source_device, verification_status)`.
- `HbA1cRecord(id, condition_case_id, patient_id, value_percent, test_date, source_document_id, observation_id, verification_status)`.
- `DiabetesFollowUp(id, condition_case_id, patient_id, due_date, outstanding_test, assigned_clinician_id, care_task_id)`.

## 7. API Endpoints and Contracts
- `GET/PATCH /api/v1/condition-cases/{case_id}/diabetes/profile`
- `GET/POST /api/v1/condition-cases/{case_id}/diabetes/glucose-readings`
- `GET/POST /api/v1/condition-cases/{case_id}/diabetes/hba1c`
- `GET/POST /api/v1/condition-cases/{case_id}/diabetes/follow-ups`

## 8. Dependencies on Other Modules
- **Member 1**: `PolicyEngine.authorize(..., categories={DataCategory.DIABETES})`, `ConditionRegistryService`, `AuditService`, `EventBus`, `<ConditionModulesSlot />`.
- **Member 2**: `PatientCoreService` (timeline projection) & `MedicationCaseLink` (links insulin/metformin statements without duplication).
- **Member 4**: Optional `CoordinationService` follow-up sync.

## 9. Events Produced or Consumed
- **Produces**: `ConditionMeasurementRecorded` (with `condition_case_id`, `data_category="diabetes"`, `verification_status`).
- **Consumes / Coordinates with**: `ConditionCaseActivated` (`condition_registry` — M1).

## 10. Expected Workflows and Sequence Diagrams
See [multi-condition-patient.md](../../workflows/multi-condition-patient.md).

## 11. AI Integration Points
- Supplies trend summaries (`DiabetesSummaryDTO`, `GlucoseTrendStatsDTO`) to Member 6's consultation prep & handover drafts when caller has `DataCategory.DIABETES` access.
- Never outputs insulin adjustment instructions.

## 12. Security and Permissions
- Enforces `DataCategory.DIABETES` via `PolicyEngine`.
- Only clinicians define/update `DiabetesMonitoringPlan` and target ranges; patients record `self_reported` glucose readings; caregivers record readings only if explicitly delegated.
- Pharmacists receive `403`.

## 13. Testing Requirements
- Unit tests: `mmol/L -> mg/dL` conversion accuracy, physiological bounds validation (`> 0`), 14-day trend calculation on empty/single/multi readings.
- RBAC tests: patient blocked from modifying clinician monitoring plan target ranges (`403`); pharmacist blocked (`403`).

## 14. Acceptance Criteria
- Patient logs glucose readings and views trend chart; clinician inspects HbA1c + trends alongside shared meds/timeline; readings project cleanly to unified timeline.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| Diabetes Models, Trends & API | Implemented, tested | `app/modules/diabetes/`, migration `0005`. Checked end to end on 2026-12-03 (PostgreSQL, API and browser, synthetic data). |
| `<DiabetesCasePanel />` UI Widget | Implemented, tested | Shown on the patient dashboard and in the doctor brief. |
| Follow-ups as care tasks | Not done | `CoordinationService.create_care_task_from_followup` is available. |
