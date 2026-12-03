# AGENT_GUIDE — Patient Core (`patient_core`)

> **Primary Owner:** Member 2 (Patient Core Backend)  
> **Assignment:** [member-02-patient-core.md](../../team/assignments/member-02-patient-core.md)  
> **Code Path:** `backend/app/modules/patient_core/` | **DB Schema:** `patient_core`

---

## 1. Module Purpose
Provide the single authoritative longitudinal patient identity and shared baseline medical context (`Patient`, `PatientProfile`, allergies, general conditions, vitals/observations, encounters, signed clinical notes, and the unified chronological `TimelineEvent` projection) reused across every condition module and actor workspace.

## 2. Problems It Solves
- Prevents duplicating patient profiles across Cancer, Diabetes, or future specialty modules.
- Enables clinic-created provisional patient records before the patient creates a login account (`ADR-004`).
- Distinguishes self-reported, AI-extracted, patient-confirmed, and clinician-verified clinical facts.
- Delivers fast, permission-filtered chronological timelines via materialized projection (`ADR-006`).

## 3. Features and Submodules
- `profiles`: `Patient`, `PatientProfile`, `PatientIdentifier`, claim-code linking.
- `clinical_context`: `Allergy`, `ClinicalCondition`, `Observation`.
- `encounters`: `Encounter`, `ClinicalNote` (draft -> immutable signed + addenda).
- `timeline`: `TimelineEvent` projection table + idempotent internal domain event subscribers.

## 4. What It Owns
- PostgreSQL schema `patient_core` and all tables listed in Section 6.
- `PatientCoreServiceProtocol` (`interfaces.py`) used by Workspaces (M4), Cancer (M5), Diabetes (M7), and AI Orchestrator (M6).
- REST router mounted under `/api/v1/patients/...` and `/api/v1/encounters/...`.

## 5. What It Does NOT Own
- Authentication credentials, JWT tokens, RBAC policies, or consent grants (Member 1 `security`).
- Uploaded document bytes, OCR jobs, or `ExtractedFact` records (owned by `documents/`, though `FactConfirmed` promotes facts into `patient_core`).
- Medication statements, prescriptions, or dispensing events (`medication/`).
- Disease-specific oncology cycles or diabetes glucose logs (`cancer/`, `diabetes/`).
- Care plans, appointments, or referrals (`coordination/`).

## 6. Data Models and Relationships
- `Patient(id, user_id [nullable unique], claim_code_hash, profile_status, created_at)` 1:1 `PatientProfile(patient_id, first_name, last_name, date_of_birth, sex_at_birth, blood_type, preferred_language, emergency_contact_name, emergency_contact_phone)`.
- `PatientIdentifier(id, patient_id, system, value, issuer_org_id)`.
- `Allergy(id, patient_id, substance, reaction, severity, + ProvenanceMetadata)`.
- `ClinicalCondition(id, patient_id, label, icd_or_code, clinical_status, onset_date, linked_condition_case_id, + ProvenanceMetadata)`.
- `Observation(id, patient_id, code, label, value_numeric, value_text, unit, effective_at, condition_case_id, + ProvenanceMetadata)`.
- `Encounter(id, patient_id, organization_id, clinician_user_id, encounter_type, start_at, end_at, status)` 1:N `ClinicalNote(id, encounter_id, patient_id, author_user_id, note_type, body, signature_status, signed_at, ai_generation_id)`.
- `TimelineEvent(id, patient_id, event_time, event_type, title, summary_snippet, source_module, source_type, source_id, condition_case_id, data_category, verification_status)`.

## 7. API Endpoints and Contracts
- `POST /api/v1/patients` — Create provisional or self-owned patient profile.
- `POST /api/v1/patients/claim` — Claim provisional profile using claim code.
- `GET /api/v1/patients/{patient_id}/summary` & `PATCH /api/v1/patients/{patient_id}/profile`.
- `GET/POST /api/v1/patients/{patient_id}/allergies`, `/conditions`, `/observations`, `/encounters`.
- `POST /api/v1/encounters/{encounter_id}/notes` — Create draft or sign clinical note.
- `GET /api/v1/patients/{patient_id}/timeline?condition_case_id=...&limit=20&offset=0`.

## 8. Dependencies on Other Modules
- **Member 1 (`security`, `audit`, `events`, `shared`)**: `PolicyEngine.authorize`, `AuditService`, `EventBus`, canonical enums/DTOs.

## 9. Events Produced or Consumed
- **Produces**: `PatientCreated`, `EncounterSigned`.
- **Consumes (to update `TimelineEvent` and promote facts)**: `DocumentUploaded`, `FactConfirmed`, `PrescriptionIssued`, `MedicationDispensed`, `CareTaskCreated`, `ConditionCaseActivated`, `ConditionMeasurementRecorded`, `AIOutputReviewed`.

## 10. Expected Workflows and Sequence Diagrams
```mermaid
sequenceDiagram
    participant C as Clinician / Event
    participant PC as Patient Core Service
    participant DB as patient_core Schema
    participant AUD as Audit Service
    C->>PC: Sign ClinicalNote / Emit ConditionMeasurementRecorded
    PC->>DB: Persist Note (locked signed) / Upsert TimelineEvent
    PC->>AUD: Record AuditEvent
```
See [patient-registration.md](../../workflows/patient-registration.md) and [doctor-consultation.md](../../workflows/doctor-consultation.md).

## 11. AI Integration Points
- Provides `PatientCoreService.get_patient_summary(...)` and `get_timeline(...)` strictly filtered by `allowed_categories` to Member 6's orchestrator.
- `ClinicalNote.ai_generation_id` links drafts generated from AI handover/consultation prep without ever marking an AI output as clinician-signed automatically.

## 12. Security and Permissions
- Every endpoint requires `ActorContext` + `PolicyEngine.authorize(...)`.
- Pharmacists receive **403** on `patient_core` endpoints (`ADR-003` / RBAC matrix).
- Signed `ClinicalNote` rows reject `PUT/PATCH` modifications (`400 INVALID_STATE_TRANSITION`).

## 13. Testing Requirements
- Unit tests: claim-code verification, signed note immutability, idempotent `TimelineEvent` upserts.
- RBAC negative tests: cross-patient probe, pharmacist access blocked, caregiver restricted to permitted `data_categories`.
- Contract tests for `PatientCoreServiceProtocol`.

## 14. Acceptance Criteria
- Single `patient_id` unifies allergies, encounters, documents, medications, Cancer events, and Diabetes events in chronological order filtered by caller permissions.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| Schemas & Architecture | Complete | Defined in `patient_core/{models,schemas,interfaces}.py` |
| Core CRUD & Encounters | Complete | Implemented in `patient_core/{service,dependencies,router}.py`; tested in `backend/tests/patient_core/` |
| Timeline Event Projection | Complete | Idempotent `TimelineEvent` projection & subscribers in `patient_core/events.py` |
| Caregivers Delegation Backend | Complete (Module) | Implemented in `caregivers/` with unit, RBAC, and contract tests in `backend/tests/caregivers/`; awaiting Member 1 router/startup/Alembic integration |
