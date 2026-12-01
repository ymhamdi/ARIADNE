# Authorization & RBAC Policy Engine

Owned by `backend/app/security/policy.py` (**Member 1**). Every patient-scoped endpoint and AI pipeline MUST pass through `PolicyEngine.authorize(...)`.

---

## 1. Five-Gate Access Decision Pipeline

```mermaid
flowchart TD
    REQ["Incoming Request"] --> G1{"1. Valid JWT?"}
    G1 -->|No| D1["401 Unauthorized"]
    G1 -->|Yes| G2{"2. Active Role & Org Membership Valid?"}
    G2 -->|No| D2["403 ACCESS_DENIED_ROLE + Audit(denied)"]
    G2 -->|Yes| G3{"3. Valid Patient Relationship / Grant / Rx Token?"}
    G3 -->|No| D3["403 ACCESS_DENIED_RELATIONSHIP + Audit(denied)"]
    G3 -->|Yes| G4{"4. Action & DataCategory Within Scope?"}
    G4 -->|No| D4["403 ACCESS_DENIED_SCOPE + Audit(denied)"]
    G4 -->|Yes| G5{"5. Valid Purpose & Unexpired Consent?"}
    G5 -->|No| D5["403 CONSENT_REVOKED_OR_EXPIRED + Audit(denied)"]
    G5 -->|Yes| ALLOW["Allow Minimum Required Fields + Audit(allowed)"]
```

---

## 2. Role & Capability Permission Matrix

| Action / Resource | Patient (Self) | Assigned Clinician | Clinic Staff | Pharmacist | Caregiver |
|---|---|---|---|---|---|
| **View global summary** | Full own summary | Permitted care-team scope | Basic demographics & scheduling only | **Denied** | Only granted categories |
| **Edit profile / demographics** | Yes | Assist provisional registration | Yes (provisional registration) | **Denied** | **Denied** |
| **Upload documents** | Yes | Yes (with attribution) | Optional scan intake (if enabled) | **Denied** | Only if `upload_document` granted |
| **Review / confirm extracted facts** | `patient_confirmed` | `clinician_verified` | **Denied** | **Denied** | **Denied** |
| **Create / sign clinical note** | **Denied** | Yes (assigned clinician) | **Denied** | **Denied** | **Denied** |
| **Create / sign prescription** | **Denied** | Yes (licensed clinician role) | **Denied** | **Denied** | **Denied** |
| **Verify Rx & record dispense** | View own Rx | View Rx & dispense status | **Denied** | **Yes** (with Rx verification code only) | **Denied** |
| **Record self-reported symptoms / glucose** | Yes (`self_reported`) | Yes (`clinician_verified` / attributed) | **Denied** | **Denied** | Only if `record_symptom` / `manage_reminders` granted |
| **View Cancer / Diabetes details** | Yes | Assigned/shared clinician | **Denied** | **Denied** | Only if `cancer`/`diabetes` in grant `data_categories` |
| **Manage care tasks / appointments** | View & mark own tasks | Create & manage care plans/tasks | Manage appointments | Dispense-linked status only | Delegated task actions only |
| **Manage consent & access grants** | **Yes (full owner)** | Request access only | **Denied** | **Denied** | **Denied** |
| **View access audit history** | Own patient access log | Own actor actions | Own actor actions | Own actor actions | Own actor actions |

---

## 3. Pharmacist Least-Privilege Exception (`PharmacyPrescriptionDTO`)

When a pharmacist calls `POST /api/v1/pharmacy/prescriptions/verify` with `(prescription_id, verification_code)`:
- `PolicyEngine` validates: active `pharmacist` + active pharmacy `organization_id` + valid `verification_code` hash + unexpired prescription.
- The returned DTO includes **ONLY**:
  - `prescription_id`, `issued_at`, `valid_until`, `status`
  - `patient_reference` (display initials + verification confirmation, NOT full clinical chart)
  - `prescriber_name` & `prescriber_org_name`
  - `lines[]` (`drug_name`, `dose_text`, `route`, `frequency`, `prescribed_quantity`, `remaining_quantity`)
  - Optional severe drug allergy alert flag (boolean/substance warning only if relevant, without exposing diagnoses).
- Every verification attempt—success or failure—writes an `AuditEvent`.
