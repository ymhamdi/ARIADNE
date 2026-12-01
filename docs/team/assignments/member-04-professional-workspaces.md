# Assignment: Member 4 — Professional Workspaces (Doctor, Clinic & Pharmacy)

---

## 1. Developer Mission
Build the Care Coordination engine (`CarePlan`, `CareTask`, `Appointment`, `Referral`, `TestOrderReference`, `Notification`), the server-side workspace orchestration endpoints (`workspaces/`), and the role-specific Doctor, Clinic, and Pharmacy web portals so clinical teams and pharmacists collaborate cleanly under least-privilege boundaries.

---

## 2. Exact Scope
- **Backend (`coordination`)**: `CarePlan`, `CareTask` (including safe `status_unknown` overdue state), `Appointment`, `Referral`, `TestOrderReference`, `Notification`, emitting `CareTaskCreated` and timeline events.
- **Backend (`workspaces`)**: Stateless BFF/aggregation endpoints composing Member 2 (`patient_core`, `medication`), Member 4 (`coordination`), and Member 1 (`condition_registry`) services for Doctor patient briefs and Pharmacy dispense history.
- **Frontend (`(doctor)`, `(clinic)`, `(pharmacy)`)**:
  - **Doctor Workspace**: Assigned patient roster, multi-condition patient review brief (Core + Condition Slots + AI Handover/Prep Slots), signed `ClinicalNote` editor, `Prescription` builder, `CarePlan`/`CareTask`/`Referral` creator.
  - **Clinic Workspace**: Provisional patient registration & claim-code generation, care-team assignment (`CareTeamMembership`), appointment scheduling.
  - **Pharmacy Workspace**: Least-privilege prescription verification lookup (`prescription_id` + `verification_code`), line-by-line partial/full dispensing form, `MedicationReviewFlag` reporter—strictly without general patient history access.
- **Out of scope**: Core patient/document/medication persistence tables (Member 2), Patient/Caregiver UIs (Member 3), Cancer models & widgets (Member 5), AI prompt/LLM pipelines (Member 6), Diabetes models & widgets (Member 7).

---

## 3. Owned Files and Directories
- **Backend**:
  - `backend/app/modules/coordination/*`
  - `backend/app/modules/workspaces/*`
- **Frontend**:
  - `frontend/src/app/(doctor)/*`
  - `frontend/src/app/(clinic)/*`
  - `frontend/src/app/(pharmacy)/*`
  - `frontend/src/features/doctor-workspace/*`
  - `frontend/src/features/clinic-workspace/*`
  - `frontend/src/features/pharmacy-workspace/*`
  - `frontend/src/features/care-coordination/*`
  - `frontend/tests/professional/*`
- **Docs**:
  - `docs/modules/doctor-workspace/AGENT_GUIDE.md`
  - `docs/modules/pharmacy-workspace/AGENT_GUIDE.md`
  - `docs/modules/care-coordination/AGENT_GUIDE.md`

---

## 4. Modules Responsible For
- `coordination` (Schema: `coordination`)
- `workspaces` (Stateless BFF)
- `doctor-workspace`, `pharmacy-workspace`, `care-coordination`

---

## 5. Dependencies on Teammates
- **Depends on Member 1**: Auth/RBAC (`clinician`, `clinic_staff`, `pharmacist` roles + `X-Organization-Id` context), `OrganizationService`, `ConditionRegistryService`, `AuditService`, `EventBus`, shared frontend components (`<ConditionModulesSlot />`).
- **Depends on Member 2**: `PatientCoreService` (patient summary, encounters, signed notes, provisional patient creation) and `MedicationService` (create prescription, verify prescription, record dispense).
- **Integrates Members 5 & 7**: Cancer (`<CancerCasePanel viewerMode="clinician" />`) and Diabetes (`<DiabetesCasePanel viewerMode="clinician" />`) widgets inside Doctor patient brief slots.
- **Depends on Member 6**: AI consultation prep, handover draft approval flow, and coordination flags API (`<ClinicianAISlot />`).
- **Consumed by Member 3**: Patient-facing `CareTask` & `Appointment` read/complete endpoints from `coordination`.

---

## 6. Interfaces You Must Implement
1. `CoordinationServiceProtocol` (`coordination/interfaces.py`):
   - `list_patient_care_tasks(patient_id, ...) -> list[CareTaskDTO]`
   - `create_care_task_from_followup(...) -> CareTaskDTO` (allows Member 5 Cancer & Member 7 Diabetes follow-ups to sync tasks!)
   - `detect_overdue_tasks(patient_id) -> list[CareTaskDTO]` (marks `status_unknown`, never "non-compliant")
2. **Doctor & Pharmacy BFF Routes**:
   - `GET /api/v1/workspaces/doctor/patients`
   - `GET /api/v1/workspaces/doctor/patients/{patient_id}/brief`
   - `GET /api/v1/workspaces/pharmacy/dispense-history`

---

## 7. Forbidden Changes Without Agreement
- Do NOT write SQL against `patient_core.*`, `medication.*`, `cancer.*`, or `diabetes.*`—always use service interfaces.
- Do NOT expose patient timeline, unrelated diagnoses, or oncology/diabetes notes inside `(pharmacy)` endpoints or UI.
- Do NOT allow unsigned/AI-draft notes or prescriptions to be finalized without explicit authenticated clinician submission.

---

## 8. Suggested Implementation Order
1. Implement `coordination` DB models, CRUD APIs (`CarePlan`, `CareTask`, `Appointment`, `Referral`), overdue `status_unknown` flagger, and `CareTaskCreated` events.
2. Implement `workspaces` BFF endpoints (using mock Member 2/5 adapters initially).
3. Build `(clinic)` portal (provisional patient onboarding, appointment calendar, care-team linking).
4. Build `(doctor)` portal (assigned roster, patient brief with Members 5/6/7 slots, signed note & prescription creation, care-task creation).
5. Build `(pharmacy)` portal (verification lookup by code, partial/full dispensing workflow, review flag reporting).
6. Wire live Member 2, 5, 6, and 7 services in Phase 4.

---

## 9. Tests You Must Provide
- Unit tests for care-plan/task lifecycle and `status_unknown` detection on overdue tasks.
- RBAC negative tests: unassigned doctor blocked from `brief` (403); pharmacist attempting to access doctor brief or patient tasks blocked (403); non-clinician attempting to sign notes/prescriptions blocked (403).
- Frontend tests for Doctor prescription builder and Pharmacy partial/full dispense flow.

---

## 10. Definition of Done
- Clinic can onboard a patient and assign care team; Doctor can review an authorized patient, sign a consultation note, issue a prescription, and assign follow-up care tasks; Pharmacist can verify a prescription and record partial/full dispensing with zero leakage of full medical records.
