# AGENT_GUIDE — Caregiver Access (`caregiver-access`)

> **Primary Owners:** Member 3 (Frontend Portal & Grant UI) | Member 2 (`caregivers/` Backend Invitations) | Member 1 (`security/` Grant Enforcement)  
> **Assignment:** [member-03-patient-frontend.md](../../team/assignments/member-03-patient-frontend.md) & [member-02-patient-core.md](../../team/assignments/member-02-patient-core.md)  
> **Code Paths:** `backend/app/modules/caregivers/` (M2), `frontend/src/app/(caregiver)/` & `frontend/src/features/caregiver-access/` (M3)

---

## 1. Module Purpose
Enable patients to delegate practical care support (viewing appointments, managing medication/task reminders, checking discharge checklists) to trusted family members or caregivers with granular category/action scopes and instant revocation.

## 2. Problems It Solves
- Prevents all-or-nothing account sharing where patients hand over login passwords to relatives.
- Keeps sensitive diagnoses hidden unless explicitly selected by the patient.
- Allows caregivers to coordinate practical day-to-day follow-up from their own authenticated account.

## 3. Features and Submodules
- **Patient Sharing Controls** (in `(patient)/sharing`): Invite caregiver via email/phone, select explicit `permitted_actions[]` & `data_categories[]`, set expiration date, view active grants & audit log, revoke instantly.
- **Invitation Acceptance** (M2 `caregivers` API): Verify single-use invitation token and materialize `iam.PatientAccessGrant(grant_type="caregiver_delegation")`.
- **Caregiver View** (`(caregiver)` UI): Limited dashboard displaying only permitted categories/tasks for granted patients.

## 4. What It Owns
- `caregivers` backend module (`CaregiverInvitation` model, invite/accept endpoints) — **Member 2**.
- `features/caregiver-access/` & `app/(caregiver)/` UI — **Member 3**.

## 5. What It Does NOT Own
- Runtime `PatientAccessGrant` enforcement, `ConsentRecord` storage, and `PolicyEngine` (Member 1 `security`).
- Authoritative `Appointment`, `CareTask`, or `PatientProfile` records.

## 6. Data Models and Relationships
- `CaregiverInvitation(id, patient_id, invited_contact, token_hash, requested_actions[], requested_categories[], valid_until, status, created_at)` -> on acceptance calls `ConsentService.create_grant(...)` creating `iam.PatientAccessGrant` + `iam.ConsentRecord`.

## 7. API Endpoints and Contracts
- `POST /api/v1/patients/{patient_id}/caregivers/invitations` (Member 2)
- `POST /api/v1/caregivers/invitations/{token}/accept` (Member 2)
- `DELETE /api/v1/patients/{patient_id}/access-grants/{grant_id}` (Member 1)
- `GET /api/v1/patients/{patient_id}/access-history` (Member 1)

## 8. Dependencies on Other Modules
- **Member 1**: `ConsentService`, `PolicyEngine`, `AuditService`, `ConsentRevoked` event.
- **Member 2**: `PatientCoreService` (minimal patient label for permitted view).
- **Member 4**: `CoordinationService` (appointments & care tasks when granted).

## 9. Events Produced or Consumed
- Consumes `ConsentRevoked` (M1) to expire pending invitations or clear caregiver summary caches immediately.

## 10. Expected Workflows and Sequence Diagrams
See [consent-and-permissions.md](../../security/consent-and-permissions.md).

## 11. AI Integration Points
- None in MVP; caregiver plain-language checklist help can only invoke Member 6 endpoints if patient explicitly grants `documents`/`care_tasks` read scope to the caregiver.

## 12. Security and Permissions
- Never offer a `"full_access"` preset checkbox.
- Expired or revoked grants immediately return `403 CONSENT_REVOKED_OR_EXPIRED` on every subsequent API call.
- Caregiver UI hides ungranted tabs AND backend rejects unauthorized API calls independently.

## 13. Testing Requirements
- Invitation token single-use and expiry tests.
- Revocation enforcement test: caregiver views appointment -> patient revokes grant -> next API request fails with `403`.
- Frontend test confirming denied categories never render in `(caregiver)` view.

## 14. Acceptance Criteria
- Patient invites caregiver with `view_appointments` + `manage_reminders` only; caregiver accepts and sees only appointments/reminders; patient revokes access and caregiver immediately loses access with full audit trail.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| Invitations, acceptance, delegated summary (`app/modules/caregivers/`) | Implemented, tested | Member 2. Mounted in `api/v1/router.py`; tables in migration `0006_caregivers`. The one-time code is returned once by `POST /patients/{id}/caregivers/invitations` and only its hash is stored. |
| `GET /caregivers/patients` | Implemented, tested | Added by Member 4 during integration. `caregiver` role only; lists people whose grant is active now, by initials. Revoked and expired access drops out. |
| Sharing page and caregiver portal UI | Implemented, tested | Member 3. The patient sees the code once and hands it over in person: **nothing is sent by email or SMS**. The caregiver enters it on the caregiver home page. |
| Pending invitations on the Sharing page | Implemented, tested | Listed from `GET /patients/{id}/caregivers/invitations?status=pending`; the patient can withdraw a code before it is used. |
