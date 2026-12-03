# AGENT_GUIDE — Patient Workspace (`patient-workspace`)

> **Primary Owner:** Member 3 (Patient Frontend)  
> **Assignment:** [member-03-patient-frontend.md](../../team/assignments/member-03-patient-frontend.md)  
> **Code Path:** `frontend/src/app/(patient)/`, `frontend/src/features/{patient-dashboard,timeline,document-vault,patient-medications}/`

---

## 1. Module Purpose
Deliver the primary Patient Web/PWA experience where patients inspect their health summary, upload medical documents, confirm or correct AI-extracted facts against original source pages, browse their unified timeline, track medications, and manage sharing permissions.

## 2. Problems It Solves
- Gives patients continuity across clinics, labs, and multiple chronic conditions in one place.
- Prevents blind trust in OCR/AI extraction by placing candidate facts side-by-side with source document pages.
- Surfaces clear provenance badges so patients know what is self-reported vs clinician-verified.

## 3. Features and Submodules
- `patient-dashboard`: Summary cards (allergies, active conditions, upcoming tasks/appointments, condition slot tabs).
- `timeline`: Filterable chronological feed (`All`, `Core`, `Cancer`, `Diabetes`) with provenance badges.
- `document-vault`: Drag-and-drop upload, job status polling (`queued` -> `completed`), PDF/image viewer, fact review action bar (`Confirm`, `Edit & Confirm`, `Reject`).
- `patient-medications`: Active `MedicationStatement` list, condition tags, prescription & dispensing status.

## 4. What It Owns
- Route pages under `frontend/src/app/(patient)/`.
- Feature components, hooks, and local mock adapters under `patient-dashboard/`, `timeline/`, `document-vault/`, `patient-medications/`.
- Patient UI tests under `frontend/tests/patient/`.

## 5. What It Does NOT Own
- Shared auth context, API client, and `components/ui/*` primitives (Member 1).
- Backend API implementations (`patient_core/`, `documents/`, `medication/` — Member 2).
- Caregiver UI components (`features/caregiver-access/` — owned by Member 3 in separate module guide).
- Cancer (`features/cancer/` — Member 5) and Diabetes (`features/diabetes/` — Member 7) internal widget components, plus shared slot container (`features/conditions/` — Member 1).
- AI chat/explanation internals (`features/ai-assistant/` — Member 6).

## 6. Data Models and Relationships
Consumes typed DTOs mirrored in `frontend/src/lib/types/` for: `PatientSummaryDTO`, `TimelineEventDTO`, `DocumentDTO`, `ExtractedFactDTO`, `MedicationStatementDTO`, `PrescriptionDTO`, `CareTaskDTO`.

## 7. API Endpoints and Contracts
Calls Member 2 (`patients/*`, `documents/*`, `extractions/*`, `medications/*`), Member 4 (`care-tasks`, `appointments`), Member 1 (`condition-cases`), Member 5 (`cancer/*`), Member 7 (`diabetes/*`), and Member 6 (`ai/patients/*`) REST endpoints defined in [api-contracts.md](../../contracts/api-contracts.md).

## 8. Dependencies on Other Modules
- **Member 1**: Auth session, `api-client`, UI components, `<ConditionModulesSlot />` & `<ConditionCaseBadges />`.
- **Member 2**: Patient Core, Document Vault, Medications APIs (mocked locally until Phase 4).
- **Member 4**: Care tasks & appointments APIs.
- **Members 5 & 7**: Mounted via Member 1's `<ConditionModulesSlot viewerMode="patient" />` (`CancerCasePanel` & `DiabetesCasePanel`).
- **Member 6**: Mounts `<PatientQAPanel />` and `<PlainLanguageExplainModal />`.

## 9. Events Produced or Consumed
Frontend reacts to HTTP responses and polls `GET /api/v1/patients/{id}/documents` while `job_status` is `queued` or `processing`.

## 10. Expected Workflows and Sequence Diagrams
```mermaid
sequenceDiagram
    participant U as Patient
    participant UI as Document Vault UI (M3)
    participant API as Document Vault API (M2)
    U->>UI: Select PDF & DocumentType -> Upload
    UI->>API: POST /patients/{id}/documents
    API-->>UI: 202 Accepted (job_id, status="queued")
    loop Poll until completed
        UI->>API: GET /patients/{id}/documents
    end
    UI->>API: GET /documents/{doc_id}/extractions
    U->>UI: Inspect source page & click Confirm/Correct
    UI->>API: POST /extractions/{fact_id}/review
```

## 11. AI Integration Points
- Hosts `<PatientQAPanel />` and plain-language explanation button from Member 6's `features/ai-assistant`.
- Displays explicit `AI Extracted — Please Verify` tags on unreviewed `ExtractedFact` items.

## 12. Security and Permissions
- Route guard redirects unauthenticated users or non-`patient` active contexts to role switcher.
- Streams private documents via authenticated fetch/blob URLs—never stores public unauthenticated links.

## 13. Testing Requirements
- Component tests for timeline condition filter, document upload + fact review confirmation/correction, and provenance badge rendering.
- End-to-end smoke flow with mock adapter and live backend in Phase 4/5.

## 14. Acceptance Criteria
- Mobile-responsive patient portal supporting profile summary, document upload + fact review, unified timeline, medication tracking, and pluggable Cancer/Diabetes/AI panels.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| Route Groups & Dashboard | Implemented, tested | Checked end to end on 2026-12-03 (PostgreSQL, API and browser, synthetic data). |
| Timeline & Document Review UI | Implemented, tested | Same check. |
| Meds & Slot Integration | Implemented, tested | Medicines, prescriptions with the quantity collected, condition panels and the AI assistant page. |
