# Workflow 3: Doctor Reviewing Profile & Conducting Consultation

Covers **Test Workflows 3 & 4**: Doctor reviewing an authorized patient profile, creating/signing a consultation note, and scheduling follow-up care tasks.

---

## 1. Participants & Modules
- **Actors**: Assigned Doctor (`X-Active-Role: clinician`, `X-Organization-Id: clinic_or_hospital_id`)
- **Modules**: `security` (M1), `condition_registry` (M1), `workspaces` (M4), `patient_core` (M2), `coordination` (M4), `cancer` (M5), `diabetes` (M7), `ai` (M6), `doctor-workspace` UI (M4)

---

## 2. End-to-End Sequence

```mermaid
sequenceDiagram
    participant D as Doctor
    participant DW as Doctor Portal (M4)
    participant BFF as Workspaces BFF (M4)
    participant IAM as PolicyEngine (M1)
    participant PC as Patient Core (M2)
    participant AI as AI Orchestrator (M6)
    participant COORD as Coordination (M4)

    D->>DW: Open assigned patient
    DW->>BFF: GET /api/v1/workspaces/doctor/patients/{id}/brief
    BFF->>IAM: authorize(clinician, patient_id, action="read", categories=requested)
    IAM-->>BFF: Allowed categories + AuditEvent(allowed)
    BFF->>PC: get_patient_summary(id, allowed_categories)
    BFF-->>DW: Composed DoctorPatientBriefDTO (Profile, Allergies, Meds, Conditions, Open Tasks)

    opt Optional Consultation Prep
        D->>AI: POST /api/v1/ai/patients/{id}/consultation-prep
        AI-->>DW: Cited pre-visit summary (ai_status="draft")
    end

    D->>PC: POST /api/v1/patients/{id}/encounters
    D->>PC: POST /api/v1/encounters/{enc_id}/notes (body, signature_status="signed")
    PC->>PC: Lock ClinicalNote immutable + Emit EncounterSigned -> Update TimelineEvent
    D->>COORD: POST /api/v1/patients/{id}/care-tasks (follow-up test/visit due date)
    COORD->>PC: Emit CareTaskCreated -> Update TimelineEvent
```

---

## 3. Security & Clinical Safety Checks
- An unassigned doctor calling `/workspaces/doctor/patients/{id}/brief` without `CareTeamMembership` or `PatientAccessGrant` receives `403 ACCESS_DENIED_RELATIONSHIP` + denied `AuditEvent`.
- Once `signature_status = "signed"`, editing the note via `PATCH` is rejected (`400 INVALID_STATE_TRANSITION`); corrections must be filed as signed addenda.
- AI handover/consultation summaries remain marked `draft` until explicitly approved or authored into a signed note by the clinician.
