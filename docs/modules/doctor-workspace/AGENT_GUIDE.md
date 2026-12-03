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

Branch `feat/m4-youssef-workspaces-bff` (2026-12-02, stacked on `feat/m4-youssef-care-coordination`).

| Component | Status | Evidence / notes |
|---|---|---|
| `GET /workspaces/doctor/patients` (roster) | Implemented, tested | Every directory link is re-checked against the live PolicyEngine (revoked/stale links drop out); per-patient audit row; patients with `status_unknown` follow-ups sorted first. |
| `GET /workspaces/doctor/patients/{id}/brief` | Implemented, tested | Clinician-only role gate, then `PolicyEngine.authorize` for the relationship. Each section is loaded only if its `DataCategory` is allowed; otherwise `null` + listed in `withheld_sections`. Out-of-scope condition cases are dropped silently (never reveal a diagnosis). |
| Mock labelling | Implemented, tested | `mock_sections` lists every section served by a MOCK_ADAPTER so the UI can badge it. |
| Upstream services | Real, except medication | On `dev`: Patient Core (Member 2, `PatientCoreDirectoryAdapter`), Condition Registry and care-team directory (Member 1, `ConditionRegistryAdapter` / `CareTeamDirectoryAdapter`, wired by Member 1), care tasks and appointments (`coordination`). **Medication stays a MOCK_ADAPTER** until Member 2 ships `medication`; the brief lists it in `mock_sections`. |
| Tests | `pytest app/modules/workspaces/tests` → **17 passed** | Assigned 200 / unassigned 403 / pharmacist, clinic staff, patient 403 / revoked share 403 / scope filtering / audit. |
| Clinic BFF | Not started | Clinic screens call Member 2 (`POST /patients`) and Member 1 (`POST /patients/{id}/care-team`) directly. |
| Doctor portal (`/doctor/dashboard`, `/doctor/patients/[patientId]`) | Implemented, tested against MOCK_ADAPTERs (branch `feat/m4-youssef-doctor-workspace`) | Roster; brief with "Not shared with you" notice, provenance badges and condition records rendered through Member 1's `<ConditionSlotPanel />` (branch `feat/m4-youssef-doctor-module-slots`; modules register clinician widgets in `CLINICIAN_CONDITION_RENDERERS`); care-task board + form; note editor (no auto-save, explicit sign confirmation, locks after signing); prescription builder (per-line validation, prescriber confirmation, non-blocking recorded-allergy reminder, verification code shown once). `vitest` 10 tests in `tests/professional/DoctorWorkspace.test.tsx`; `next build` OK. Not yet run against a live backend. |
| Note / prescription writes | Notes aligned with Member 2; prescriptions pending | Encounter and note types match Member 2's `patient_core` (branch `PatientCoreBackend`, 2026-12-02): `POST /patients/{id}/encounters`, `POST /encounters/{id}/notes` with `signature_status: "signed"`. Prescriptions (`POST /patients/{id}/prescriptions`) still follow the data dictionary until Member 2 ships `medication`. |
| Diabetes panel in the brief | Wired, tested (branch `feat/m4-youssef-doctor-diabetes-panel`, stacked on `feat/m4-youssef-doctor-module-slots` and Member 7's `feat/m7-diabete-module`) | `CLINICIAN_CONDITION_RENDERERS.diabetes` is Member 7's `<DiabetesCasePanel />`: trends, HbA1c, follow-ups, glucose entry, and the doctor's fasting target and monitoring plan. It loads `/condition-cases/{id}/diabetes/*` itself with the signed-in session. The BFF already drops diabetes records outside the doctor's scope, so the panel is then never rendered and nothing is requested. **Needs the diabetes router mounted and its tables migrated (Member 1)**: until then the live panel answers "Case not found". Oncology records keep the neutral slot until Member 5's panel is on `dev`. |
| AI assistant tab | Wired, tested with a stubbed network (branch `feat/m4-youssef-doctor-module-slots`) | The patient page passes Member 6's `<AIAssistantSlot viewerRole={active role} />` into a separate "AI assistant" tab (Q&A, consultation prep, handover draft with review). Nothing calls the AI until the doctor clicks; with `NEXT_PUBLIC_USE_MOCKS=true` the tab says it is not connected (the AI module has no mock adapter). On `dev` Member 6's orchestrator still answers from its own synthetic stand-ins (Patient Core, coordination, conditions, medication), so the page sets `AI_READS_PATIENT_RECORDS = false` and the tab shows a **"Sample data only"** warning; flip it once real services are passed to `get_ai_orchestrator` (care-coordination guide, "Member 6 (AI) integration"). `vitest` 10 tests in `tests/professional/DoctorModuleSlots.test.tsx` (slots, diabetes panel, AI tab). |
| Clinic portal | Implemented | See the clinic section below. |

### Contract change proposal (Member 1) — done
`list_clinician_patients` is implemented by Member 1 (`OrganizationService.list_clinician_patients` + `ConsentService.list_clinician_share_grants`, combined in `workspaces/adapters.py::CareTeamDirectoryAdapter`). `MockCareTeamDirectory` remains for unit tests only.

### Hand-off (Member 1) — done
`app.modules.workspaces.router` is mounted in `app/api/v1/router.py` on `dev`.

### Clinic portal (`/clinic/dashboard`) — branch `feat/m4-youssef-clinic-workspace`

| Component | Status | Evidence / notes |
|---|---|---|
| Provisional patient registration | Implemented; request/response aligned with Member 2's `patient_core` (branch `PatientCoreBackend`) | Validated demographics (Path B of `patient-registration.md`), optional primary clinician (`initial_clinician_user_id`). The 43-character claim code is shown once, wraps, and can be copied or printed. The live adapter maps the nested `PatientCreateResponseDTO` and refuses a non-provisional result. |
| Care-team assignment | Implemented, tested against MOCK_ADAPTER | Role presets (GP / endocrinologist / oncologist / consultant) pre-select categories; condition records only for the matching specialty; staff can narrow before saving. |
| Appointment scheduling | Implemented, tested against MOCK_ADAPTER | Uses the coordination API (`clinic_staff` may create appointments); future-only, location required in person; upcoming list per patient. |
| Tests | `vitest` 5 tests in `tests/professional/ClinicWorkspace.test.tsx`; `next build` OK | Not yet run against a live backend. |

Requests for teammates:
- **Member 1 (proposal):** `GET /api/v1/organizations/{org_id}/memberships?role=clinician` → `[{user_id, display_name}]`, so clinic staff can pick a clinician. Mocked until then.
- **Member 2:** done on their side (`PatientCoreBackend`): `POST /api/v1/patients` by clinic staff returns `{patient, profile, identifiers, claim_code}`. Still missing: a clinic-wide patient list, so the portal works with patients registered in the session or pasted by id.
