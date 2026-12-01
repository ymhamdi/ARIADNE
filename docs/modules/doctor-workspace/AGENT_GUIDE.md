# AGENT_GUIDE — Doctor Workspace (`doctor-workspace`)

> **Primary Owner:** Member 4 (Professional Workspaces)  
> **Assignment:** [member-04-professional-workspaces.md](../../team/assignments/member-04-professional-workspaces.md)  
> **Code Path:** `backend/app/modules/workspaces/` (doctor/clinic routes), `frontend/src/app/{(doctor),(clinic)}/`, `frontend/src/features/{doctor-workspace,clinic-workspace}/`

---

## 1. Module Purpose
Provide clinicians and clinic staff with focused, authorized clinical workspaces to review longitudinal patient briefs across conditions, author and sign consultation notes, issue prescriptions, manage care plans/referrals, and onboard patients cleanly.

## 2. Problems It Solves
- Replaces fragmented paper folders with a permission-filtered multi-condition clinician brief.
- Separates AI-generated consultation prep / handover drafts from clinician-signed clinical notes and prescriptions.
- Enables clinic staff to register provisional patients and assign care-team relationships without granting clinic staff access to private clinical notes.

## 3. Features and Submodules
- `workspaces` (Backend BFF): Doctor assigned patient roster & composed `PatientBriefDTO`.
- `doctor-workspace` (Frontend): Roster, Patient Brief (Allergies + Meds + Timeline + Condition Slots), Signed Note editor, Prescription builder, Care Plan & Referral panel, AI Handover approval flow.
- `clinic-workspace` (Frontend): Provisional patient registration + claim-code print/display, Care-team assignment, Appointment calendar.

## 4. What It Owns
- `backend/app/modules/workspaces/` doctor & clinic BFF routers/services.
- `frontend/src/app/(doctor)/`, `frontend/src/app/(clinic)/`, `frontend/src/features/doctor-workspace/`, `frontend/src/features/clinic-workspace/`.

## 5. What It Does NOT Own
- Core tables for `Patient`, `Encounter`, `ClinicalNote`, `Prescription`, `CareTeamMembership`, `CancerCase`, `DiabetesCase`, or AI prompts.
- Direct SQL queries against any other module's schema.
- Pharmacy dispensing views (`pharmacy-workspace/`).

## 6. Data Models and Relationships
Stateless orchestration layer composing DTOs: `DoctorRosterItemDTO`, `DoctorPatientBriefDTO(profile, allergies, active_meds, recent_timeline, active_condition_cases, open_care_tasks)`.

## 7. API Endpoints and Contracts
- `GET /api/v1/workspaces/doctor/patients` — List patients assigned via `CareTeamMembership` or active `PatientAccessGrant`.
- `GET /api/v1/workspaces/doctor/patients/{patient_id}/brief` — Composed authorized patient summary.
- Writes delegate to Member 2 (`POST /encounters`, `POST /encounters/{id}/notes`, `POST /patients/{id}/prescriptions`) and Member 4 (`POST /care-plans`, `POST /care-tasks`, `POST /referrals`).

## 8. Dependencies on Other Modules
- **Member 1**: `PolicyEngine`, `OrganizationService` (`CareTeamMembership` management), `ConditionRegistryService`, Auth shell (`<ConditionModulesSlot />`).
- **Member 2**: `PatientCoreService`, `MedicationService`.
- **Members 5 & 7**: Cancer (`<CancerCasePanel viewerMode="clinician" />`) and Diabetes (`<DiabetesCasePanel viewerMode="clinician" />`) widgets inside Doctor slots.
- **Member 6**: `<ConsultationPrepCard />`, `<HandoverDraftPanel />`, and coordination flags.

## 9. Events Produced or Consumed
Delegates mutations to Member 2 (`EncounterSigned`, `PrescriptionIssued`) and `coordination` (`CareTaskCreated`).

## 10. Expected Workflows and Sequence Diagrams
See [doctor-consultation.md](../../workflows/doctor-consultation.md).

## 11. AI Integration Points
- Embeds Member 6's Consultation Prep summary and Handover Draft editor.
- Doctor MUST explicitly review and sign/approve any AI handover draft (`POST /api/v1/ai/outputs/{id}/review`); AI never signs notes or emits prescriptions.

## 12. Security and Permissions
- Requires `X-Active-Role: clinician` (or `clinic_staff` for `(clinic)`) + verified `X-Organization-Id`.
- `GET /brief` checks `PolicyEngine.authorize` and strips any `DataCategory` not included in the clinician's care relationship or grant.

## 13. Testing Requirements
- Backend BFF tests: assigned clinician succeeds; unassigned clinician returns `403`; pharmacist returns `403`.
- Frontend tests: prescription builder validation, signed note lock banner, AI draft approval flow.

## 14. Acceptance Criteria
- Clinician can inspect a multi-condition patient brief, sign a note, issue a signed prescription with verification code, and schedule follow-up care tasks cleanly.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| Doctor & Clinic BFF APIs | Not Started | Planned Phase 3 |
| Doctor & Clinic Frontend Portals | Not Started | Planned Phase 3 |
