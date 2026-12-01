# Consent & Permissions Lifecycle

Owned by `backend/app/security/` (**Member 1**) and surfaced via `caregivers` (**Member 2**) + Patient UI (**Member 3**).

---

## 1. Consent Principles

1. **Explicit & Scoped**: Every `PatientAccessGrant` specifies exact `data_categories[]`, `permitted_actions[]`, `purpose`, `valid_from`, and `valid_until` (no unbounded `"full_access"` default).
2. **Immutable History**: Updating or revoking access creates a new `ConsentRecord` row rather than mutating historical records (`ADR-003`).
3. **Instant Revocation**: Calling `DELETE /api/v1/patients/{patient_id}/access-grants/{grant_id}` sets `status = "revoked"`, appends `ConsentRecord(decision="revoked")`, emits `ConsentRevoked`, and blocks subsequent API + AI requests immediately.

---

## 2. Caregiver Delegation Model

```mermaid
sequenceDiagram
    participant P as Patient
    participant CG_API as Caregivers Module (M2)
    participant IAM as Security / Consent (M1)
    participant CG as Caregiver User

    P->>CG_API: Invite caregiver (contact, actions=["view_appointments","manage_reminders"], categories=["appointments","care_tasks"], valid_until)
    CG_API-->>CG: Send single-use invitation token
    CG->>CG_API: POST /api/v1/caregivers/invitations/{token}/accept (authenticated)
    CG_API->>IAM: Create PatientAccessGrant(grant_type="caregiver_delegation") + ConsentRecord("granted")
    IAM-->>CG_API: grant_id
    CG_API-->>P: Notify caregiver active
```

---

## 3. Clinician & Care-Team Access

Clinician access is authorized through **either**:
- An active `CareTeamMembership` (when assigned to treat the patient at a clinic/hospital, e.g., oncology team or endocrinologist), scoped to the relevant specialty/categories or patient-approved summary, OR
- An explicit `PatientAccessGrant(grant_type="clinician_share")` created by the patient when sharing records with a new or external specialist.

Patients can inspect all active care-team links, active grants, and historical `AuditEvent` accesses via `GET /api/v1/patients/{patient_id}/access-history`.
