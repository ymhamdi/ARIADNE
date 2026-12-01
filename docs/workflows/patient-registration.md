# Workflow 1: Patient Registration & Provisional Profile Claiming

Covers **Test Workflow 1**: Patient registration and profile creation (self-registered OR clinic-assisted provisional onboarding).

---

## 1. Participants & Modules
- **Actors**: Patient, Clinic Staff (optional)
- **Modules**: `security` (M1), `organizations` (M1), `patient_core` (M2), `audit` (M1), `(auth)` (M1), `(clinic)` (M4), `(patient)` (M3)

---

## 2. Path A — Self-Registration

```mermaid
sequenceDiagram
    participant P as Patient Browser
    participant AUTH as IAM Auth (M1)
    participant PC as Patient Core (M2)
    participant AUD as Audit (M1)

    P->>AUTH: POST /api/v1/auth/register (email/phone, password, display_name)
    AUTH-->>P: 201 Created + JWT access token (role="patient")
    P->>PC: POST /api/v1/patients (PatientProfile demographics, allergies optional)
    PC->>PC: Create Patient(user_id=actor.user_id, profile_status="active") + PatientProfile
    PC->>AUD: AuditEvent(action="patient.created", outcome="allowed")
    PC-->>P: 201 Created (patient_id)
```

---

## 3. Path B — Clinic Provisional Registration + Later Claiming (`ADR-004`)

1. Authenticated `clinic_staff` calls `POST /api/v1/patients` with demographics (`user_id = null`, `profile_status = "provisional"`).
2. Server generates a high-entropy one-time `claim_code`, stores `claim_code_hash`, assigns initial `CareTeamMembership` for the clinic, and returns the printed/one-time `claim_code` once to clinic staff.
3. Later, the patient registers a `User` account via `POST /api/v1/auth/register` and calls `POST /api/v1/patients/claim` with `claim_code`.
4. `patient_core` verifies `claim_code_hash`, binds `Patient.user_id = current_user.id`, transitions `profile_status = "active"`, invalidates the claim code, and writes an `AuditEvent`.

---

## 4. Acceptance Assertions
- Duplicate email/phone registration returns `409 DUPLICATE_RESOURCE`.
- Unclaimed provisional profile cannot be read by unrelated users or clinics outside `CareTeamMembership`.
- `PatientCreated` domain event is emitted and audited.
