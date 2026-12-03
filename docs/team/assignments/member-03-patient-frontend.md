# Assignment: Member 3 — Patient Frontend

---

## 1. Developer Mission
Deliver an intuitive, trustworthy, mobile-responsive Patient Web/PWA Workspace and Caregiver View where patients control their unified medical timeline, upload and verify documents with visible source citations, track medications, and safely grant or revoke caregiver permissions.

---

## 2. Exact Scope
- `(patient)` Next.js route group & feature modules:
  - Patient health dashboard (summary, allergies, conditions, active condition badges/slots, pending tasks summary).
  - Unified chronological medical timeline with condition filter (`All` / `Core` / `Cancer` / `Diabetes`) and provenance/verification badges.
  - Document Vault UI (PDF/image upload, processing status indicator, side-by-side source viewer + extracted fact confirmation/correction/rejection).
  - Patient Medications & Prescriptions view (active medications, linked conditions, prescription status, dispensing progress, self-reported medication entry).
  - Consent & Caregiver Management UI (create scoped access grants, invite caregivers with granular action/category checkboxes, inspect access audit history, one-click revocation).
- `(caregiver)` Next.js route group:
  - Restricted caregiver dashboard rendering **only** delegated appointments, reminders, and permitted checklists.
- **Out of scope**: Auth login/role-switcher shell & UI primitives (Member 1), backend Python modules (Member 2), Doctor/Clinic/Pharmacy UIs (Member 4), Cancer internal component code (Member 5), AI chat/summary internal logic (Member 6), Diabetes internal component code (Member 7).

---

## 3. Owned Files and Directories
- **Frontend**:
  - `frontend/src/app/(patient)/*`
  - `frontend/src/app/(caregiver)/*`
  - `frontend/src/features/patient-dashboard/*`
  - `frontend/src/features/timeline/*`
  - `frontend/src/features/document-vault/*`
  - `frontend/src/features/patient-medications/*`
  - `frontend/src/features/caregiver-access/*`
  - `frontend/tests/patient/*`, `frontend/tests/caregiver/*`
- **Docs**:
  - `docs/modules/patient-workspace/AGENT_GUIDE.md`
  - `docs/modules/caregiver-access/AGENT_GUIDE.md`

---

## 4. Modules Responsible For
- `patient-workspace`
- `caregiver-access` (frontend workspace & consent controls)

---

## 5. Dependencies on Teammates
- **Depends on Member 1**: `frontend/src/lib/api-client`, auth context, UI design system (`components/ui`), and consent/access-history APIs.
- **Depends on Member 2**: Patient Core, Timeline, Document Vault/Fact Review, Medications, and Caregiver Invitation APIs. *(Build against local typed mock adapters in `src/features/*/mocks.ts` until APIs merge.)*
- **Depends on Member 4**: Read/complete endpoints for patient `CareTask` & `Appointment` lists.
- **Integrates Condition Slots (Members 1, 5, 7)**: Embeds Member 1's `<ConditionModulesSlot />` / `<ConditionCaseBadges />` rendering Member 5's Cancer and Member 7's Diabetes panels inside patient tabs (`viewerMode="patient"`).
- **Integrates Member 6 Slots**: Embeds Member 6's exported `<PatientQAPanel />` / `<PlainLanguageExplainModal />` widgets inside patient views.

---

## 6. Interfaces You Must Implement
1. **Route Entrypoints**:
   - `/patient/dashboard`, `/patient/timeline`, `/patient/documents`, `/patient/medications`, `/patient/care-tasks`, `/patient/sharing`, `/patient/conditions/[caseId]`
   - `/caregiver/dashboard`, `/caregiver/tasks`
2. **Slot Hosting Contract**:
   - Host `<ConditionModulesSlot patientId={...} viewerMode="patient" />` cleanly without hardcoding disease forms inside `patient-dashboard`.
   - Host `<AIAssistantSlot patientId={...} contextScope="patient" />` cleanly.
3. **Mandatory Provenance Badges**:
   - Render distinct visual indicators for `clinician_verified`, `patient_confirmed`, `self_reported`, `ai_extracted`, and `ai_draft` (`AI Draft — Review Needed`).

---

## 7. Forbidden Changes Without Agreement
- Do NOT edit `frontend/src/lib/`, `frontend/src/components/ui/`, `(doctor)`, `(clinic)`, `(pharmacy)`, `features/cancer/`, `features/diabetes/`, or `features/ai-assistant/`.
- Do NOT expose unconfirmed `ai_extracted` facts as verified clinical records in UI summaries.
- Do NOT render a "Grant Full Access" checkbox for caregivers—enforce explicit category & action selection.

---

## 8. Suggested Implementation Order
1. Set up `(patient)` layout, navigation, and dashboard shell using Member 1's layout/UI primitives + mock adapter toggle.
2. Build `timeline` feature with condition filter chips and provenance badges.
3. Build `document-vault` upload, processing polling, and side-by-side `ExtractedFact` review/correction UI.
4. Build `patient-medications` (active meds + prescription dispensing tracker) and patient `care-tasks` checklist.
5. Build `caregiver-access` (invite + granular permission toggles + access audit log + instant revoke) and `(caregiver)` restricted view.
6. Wire Condition slots (Members 1/5/7), Member 6 AI slots, and switch mock adapters to live API endpoints in Phase 4.

---

## 9. Tests You Must Provide
- Component & integration tests (Vitest / React Testing Library or Playwright) covering:
  - Provenance badge distinction (`ai_extracted` vs `clinician_verified`).
  - Document upload -> fact correction/confirmation workflow.
  - Caregiver grant creation & revocation UI state update.
  - Restricted `(caregiver)` view confirming denied/unshared sections are absent and non-fetchable.

---

## 10. Definition of Done
- Patient can complete registration/claim, upload a synthetic discharge summary, confirm extracted facts, view unified Cancer+Diabetes timeline, manage caregiver permissions, and view prescriptions cleanly on desktop & mobile viewports.
- All mock adapters cleanly toggled off in Phase 4 integration with zero TypeScript errors.
