# API Contracts & REST Conventions

All backend HTTP endpoints live under `/api/v1` and enforce JSON request/response validation via Pydantic v2.

---

## 1. Global HTTP Conventions

| Aspect | Standard |
|---|---|
| **Base Path** | `/api/v1` |
| **Authentication** | `Authorization: Bearer <access_jwt>` (except `/api/v1/auth/login`, `/api/v1/auth/register`, `/api/v1/health`) |
| **Context Headers** | Optional `X-Active-Role: <ActorRole>`, `X-Organization-Id: <uuid>`, `X-Access-Purpose: <AccessPurpose>` (validated server-side against user memberships) |
| **Request Tracking** | Optional client `X-Request-Id`; server echoes/generates `X-Request-Id` on every response and error |
| **Timestamps** | UTC ISO-8601 (`2026-12-01T10:15:30Z`) |
| **Identifiers** | Lowercase hyphenated UUID strings (`uuid.UUID`) |
| **File Uploads** | `multipart/form-data` for `POST /api/v1/patients/{patient_id}/documents` |
| **File Downloads** | Backend-mediated stream (`GET /api/v1/documents/{document_id}/download`) or short-lived signed URL after server-side RBAC check |
| **OpenAPI Schema** | Auto-generated at `/openapi.json`; contract tests verify breaking-change stability |

---

## 2. Standard Pagination Envelope

List endpoints accept `?limit=20&offset=0` (max `limit=100`, default `20`) and return:

```json
{
  "items": [],
  "total": 42,
  "limit": 20,
  "offset": 0,
  "has_more": true
}
```

Cursor-based pagination is optional for high-volume timeline streams (`?before=<iso_ts>&limit=20`), returning `next_cursor` alongside `items`.

---

## 3. Canonical Endpoint Registry

> **Ownership rule**: Only the listed owning module implements the endpoint handler.

### Platform, Auth, Organizations & Audit (Member 1)
| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Liveness & DB readiness check |
| `POST` | `/api/v1/auth/register` | Register user account (`email` or `phone`, `password`, `display_name`) |
| `POST` | `/api/v1/auth/login` | Issue JWT access & refresh tokens + available role contexts |
| `POST` | `/api/v1/auth/refresh` | Rotate access token |
| `GET` | `/api/v1/auth/me` | Current `User` and active memberships |
| `POST` | `/api/v1/organizations` | Register clinic, hospital, or pharmacy organization |
| `POST` | `/api/v1/organizations/{org_id}/memberships` | Assign user role in organization |
| `POST` | `/api/v1/patients/{patient_id}/care-team` | Assign clinician/org care-team relationship |
| `POST` | `/api/v1/patients/{patient_id}/access-grants` | Create scoped access grant (writes `ConsentRecord`) |
| `DELETE` | `/api/v1/patients/{patient_id}/access-grants/{grant_id}` | Revoke access grant (writes `ConsentRecord` + `ConsentRevoked` event) |
| `GET` | `/api/v1/patients/{patient_id}/access-history` | Patient/admin audit trail view. `exclude_own=true` leaves out the caller's own activity |

### Patient Core, Documents, Medications & Caregivers (Member 2)
| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/patients` | Create `Patient` + `PatientProfile` (self-registered or clinic provisional) |
| `POST` | `/api/v1/patients/claim` | Link an authenticated `User` to a provisional `Patient` via claim code |
| `GET` | `/api/v1/patients/{patient_id}/summary` | Permission-filtered global patient summary |
| `PATCH` | `/api/v1/patients/{patient_id}/profile` | Update demographics & emergency contact |
| `GET`/`POST` | `/api/v1/patients/{patient_id}/allergies` | List or record allergy |
| `GET`/`POST` | `/api/v1/patients/{patient_id}/conditions` | List or record general clinical condition |
| `GET`/`POST` | `/api/v1/patients/{patient_id}/observations` | List or record general observation/lab metric |
| `GET`/`POST` | `/api/v1/patients/{patient_id}/encounters` | List or create consultation/hospitalization encounter |
| `POST` | `/api/v1/encounters/{encounter_id}/notes` | Add draft or signed `ClinicalNote` |
| `GET` | `/api/v1/patients/{patient_id}/timeline` | Query permission-filtered unified chronological timeline |
| `POST` | `/api/v1/patients/{patient_id}/documents` | Upload PDF/image to private vault (`202 Accepted` + job ID) |
| `GET` | `/api/v1/patients/{patient_id}/documents` | List patient documents & processing statuses |
| `GET` | `/api/v1/documents/{document_id}/download` | Stream original file after RBAC + consent check |
| `GET` | `/api/v1/documents/{document_id}/extractions` | List candidate `ExtractedFact` records with `SourceReference` |
| `POST` | `/api/v1/extractions/{fact_id}/review` | Confirm, correct, or reject extracted fact (`FactReview`) |
| `GET`/`POST` | `/api/v1/patients/{patient_id}/medications` | List or add `MedicationStatement` (with optional `condition_case_ids`) |
| `GET`/`POST` | `/api/v1/patients/{patient_id}/prescriptions` | List or issue clinician-signed `Prescription` + lines |
| `POST` | `/api/v1/pharmacy/prescriptions/verify` | Verify prescription via `prescription_id` + `verification_code` (minimal DTO) |
| `POST` | `/api/v1/prescriptions/{prescription_id}/dispense-events` | Pharmacist records partial or full `DispenseEvent` |
| `POST` | `/api/v1/patients/{patient_id}/caregivers/invitations` | Invite caregiver with specific scopes & actions |
| `POST` | `/api/v1/caregivers/invitations/{token}/accept` | Caregiver accepts invitation (creates scoped `PatientAccessGrant`) |
| `GET` | `/api/v1/caregivers/patients` | `caregiver` only: people whose grant is active now (initials, allowed actions and categories) |

### Care Coordination & Professional Workspaces (Member 4)
| Method | Path | Purpose |
|---|---|---|
| `GET`/`POST` | `/api/v1/patients/{patient_id}/care-plans` | List or create clinician-approved `CarePlan` |
| `GET`/`POST` | `/api/v1/patients/{patient_id}/care-tasks` | List or create `CareTask`; `PATCH /api/v1/care-tasks/{task_id}` updates status |
| `GET`/`POST` | `/api/v1/patients/{patient_id}/appointments` | List or schedule `Appointment` |
| `GET`/`POST` | `/api/v1/patients/{patient_id}/referrals` | List or create specialist `Referral` |
| `GET` | `/api/v1/workspaces/doctor/patients` | Assigned patient roster for active doctor & organization |
| `GET` | `/api/v1/workspaces/doctor/patients/{patient_id}/brief` | Composed clinician review brief (Core + Conditions + Open Tasks) |
| `GET` | `/api/v1/workspaces/pharmacy/dispense-history` | Pharmacy organization's own dispense log |

### Condition Registry (Member 1)
| Method | Path | Purpose |
|---|---|---|
| `GET`/`POST` | `/api/v1/patients/{patient_id}/condition-cases` | List or activate condition case (`cancer`, `diabetes`) |

### Cancer Module (Member 5)
| Method | Path | Purpose |
|---|---|---|
| `GET`/`PATCH` | `/api/v1/condition-cases/{case_id}/cancer/profile` | Oncology profile & responsible team |
| `GET`/`POST` | `/api/v1/condition-cases/{case_id}/cancer/treatment-plans` | Regimen/protocol plans & chemo cycles |
| `GET`/`POST` | `/api/v1/condition-cases/{case_id}/cancer/treatment-sessions` | Planned/actual chemo or therapy sessions |
| `GET`/`POST` | `/api/v1/condition-cases/{case_id}/cancer/symptoms` | Patient-reported oncology side effects |
| `GET`/`POST` | `/api/v1/condition-cases/{case_id}/cancer/follow-ups` | Oncology follow-up schedule & pending tests |

### Diabetes Module (Member 7)
| Method | Path | Purpose |
|---|---|---|
| `GET`/`PATCH` | `/api/v1/condition-cases/{case_id}/diabetes/profile` | Diabetes type & clinician monitoring plan |
| `GET`/`POST` | `/api/v1/condition-cases/{case_id}/diabetes/glucose-readings` | Record/list blood glucose measurements + computed summary stats |
| `GET`/`POST` | `/api/v1/condition-cases/{case_id}/diabetes/hba1c` | Record/list HbA1c results |
| `GET`/`POST` | `/api/v1/condition-cases/{case_id}/diabetes/follow-ups` | Diabetes follow-up tasks & outstanding checks |

### AI Context & Assistance (Member 6)
| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/ai/patients/{patient_id}/qa` | Permission-filtered RAG Q&A returning cited sources |
| `POST` | `/api/v1/ai/patients/{patient_id}/explain` | Plain-language explanation of clinician text or document |
| `POST` | `/api/v1/ai/patients/{patient_id}/consultation-prep` | Pre-visit summary draft of recent timeline, meds, pending tasks |
| `POST` | `/api/v1/ai/patients/{patient_id}/handover-draft` | Draft clinical handover summary (`status="draft"` requiring clinician/patient approval) |
| `POST` | `/api/v1/ai/outputs/{generation_id}/review` | Approve or reject an AI draft output |
| `GET` | `/api/v1/ai/patients/{patient_id}/coordination-flags` | Non-diagnostic missing-followup / potential medication conflict flags |
