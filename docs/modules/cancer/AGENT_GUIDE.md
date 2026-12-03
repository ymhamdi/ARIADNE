# AGENT_GUIDE — Cancer Module (`cancer`)

> **Primary Owner:** Member 5 (Cancer Module)  
> **Assignment:** [member-05-cancer-module.md](../../team/assignments/member-05-cancer-module.md)  
> **Code Path:** `backend/app/modules/cancer/`, `frontend/src/features/cancer/` | **DB Schema:** `cancer`

---

## 1. Module Purpose
Extend the shared Patient Core with oncology-specific longitudinal coordination: cancer case profile, clinician-authored treatment plans and chemotherapy cycles, planned vs completed treatment sessions, patient-reported side effects, and oncology follow-ups.

## 2. Problems It Solves
- Keeps oncology regimens, chemo sessions, and side-effect logs neatly structured without forcing oncology columns into Patient Core.
- Allows a cancer patient who also has diabetes or other conditions to maintain one shared allergy, medication, and document foundation.

## 3. Features and Submodules
- `condition_registry` integration: registers `ConditionCase(module_type="cancer")`.
- `oncology_profile`: `CancerCase` (diagnosis label, date, stage summary, responsible oncology team).
- `treatment`: `TreatmentPlan`, `ChemoCycle`, `TreatmentSession` (planned vs actual date, facility, clinician note reference).
- `symptoms`: `CancerSymptomReport` (severity grade 1–5, onset, patient note, `self_reported` status).
- `follow_ups`: `OncologyFollowUp` (next review, requested tests, pending result flag).
- `frontend/src/features/cancer/`: `<CancerCasePanel viewerMode="patient|clinician" />`.

## 4. What It Owns
- `cancer` PostgreSQL schema and tables.
- `CancerServiceProtocol` (`cancer/interfaces.py`).
- REST endpoints under `/api/v1/condition-cases/{case_id}/cancer/*`.
- Frontend components under `frontend/src/features/cancer/` (`<CancerCasePanel />` implementing `ConditionSlotProps`).

## 5. What It Does NOT Own
- Shared `condition_registry` & `features/conditions/` slot container (Member 1).
- Diabetes module (`diabetes/` — Member 7).
- Patient demographics, allergies, general medications, or PDF storage (`patient_core`, `medication`, `documents` — Member 2).
- Chemotherapy regimen selection, dose calculation, or automated clinical triage (STRICTLY FORBIDDEN).

## 6. Data Models and Relationships
- `ConditionCase(id, patient_id, module_type="cancer", status, lead_clinician_id, lead_org_id, opened_at)` 1:1 `CancerCase(condition_case_id, patient_id, diagnosis_label, diagnosis_date, stage_summary, oncology_team_summary, verification_status)`.
- `CancerCase` 1:N `TreatmentPlan` 1:N `ChemoCycle` 1:N `TreatmentSession(facility_org_id, scheduled_at, actual_at, status, clinician_note_ref)`.
- `CancerCase` 1:N `CancerSymptomReport` & `OncologyFollowUp`.

## 7. API Endpoints and Contracts
- `GET/POST /api/v1/patients/{patient_id}/condition-cases`
- `GET/PATCH /api/v1/condition-cases/{case_id}/cancer/profile`
- `GET/POST /api/v1/condition-cases/{case_id}/cancer/treatment-plans`
- `GET/POST /api/v1/condition-cases/{case_id}/cancer/treatment-sessions`
- `GET/POST /api/v1/condition-cases/{case_id}/cancer/symptoms`
- `GET/POST /api/v1/condition-cases/{case_id}/cancer/follow-ups`

## 8. Dependencies on Other Modules
- **Member 1**: `PolicyEngine.authorize(..., categories={DataCategory.CANCER})`, `ConditionRegistryService`, `AuditService`, `EventBus`, `<ConditionModulesSlot />`.
- **Member 2**: `PatientCoreService` (validate `patient_id`; project events to timeline) & `MedicationCaseLink` (link oncology meds without duplication).
- **Member 4**: Optional `CoordinationService.create_care_task_from_followup` sync.

## 9. Events Produced or Consumed
- **Produces**: `ConditionMeasurementRecorded` (for treatment sessions, symptom reports, and follow-ups tagged with `condition_case_id` and `data_category="cancer"`).
- **Consumes / Coordinates with**: `ConditionCaseActivated` (`condition_registry` — M1).

## 10. Expected Workflows and Sequence Diagrams
See [multi-condition-patient.md](../../workflows/multi-condition-patient.md).

## 11. AI Integration Points
- `CancerService.get_case_summary(case_id)` supplies clinician-approved oncology context to Member 6's orchestrator ONLY when the requester holds `DataCategory.CANCER` permission.
- AI NEVER selects chemo protocols, calculates doses, or autonomously triages symptoms.

## 12. Security and Permissions
- Only the patient, authorized oncology care team, or explicitly granted clinician/caregiver with `DataCategory.CANCER` may read cancer endpoints.
- Only `clinician` role may create/edit `TreatmentPlan`, `ChemoCycle`, or clinician-verified `CancerCase` stage; patients may submit `CancerSymptomReport(verification_status="self_reported")`.
- Pharmacists receive `403`.

## 13. Testing Requirements
- Unit tests: chemo cycle/session state transitions, severity grade bounds (1–5), non-duplication of active cancer case per patient.
- RBAC tests: patient blocked from altering `TreatmentPlan` (`403`); pharmacist blocked (`403`); caregiver without `cancer` scope blocked (`403`).
- Multi-condition timeline integration test alongside Diabetes.

## 14. Acceptance Criteria
- Clinician activates Cancer case, defines treatment plan/sessions; patient logs side effects; events project cleanly to unified timeline and render inside Patient & Doctor UI slots.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| Cancer API & Events | Implemented, tested | `app/modules/cancer/`, migration `0005`. Checked end to end on 2026-12-03 (PostgreSQL, API and browser, synthetic data). |
| `<CancerCasePanel />` UI Widget | Implemented, tested | Shown on the patient dashboard and in the doctor brief. |
| Follow-ups as care tasks | Not done | `CoordinationService.create_care_task_from_followup` is available. |
