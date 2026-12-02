# WASSEL CARE — REST API contract

Base URL `/api` · JSON · `Authorization: Bearer <jwt>` · OpenAPI: `/api/openapi.json` · Swagger UI: `/api/docs`.
Python source of truth for every shape below: `backend/app/schemas/*.py` (class names in **bold**).
TypeScript mirror: `frontend/src/types/api.ts`.

Conventions (see `docs/ARCHITECTURE.md` §8): snake_case, integer ids, dates `YYYY-MM-DD`, datetimes ISO-8601 UTC
with offset, ownership miss → 404, permission/role failure → 403, unauthenticated → 401.

Error envelope (all non-2xx): **ErrorEnvelope**
```ts
{ error: { code: string; message: string; details?: unknown } }
// 422 → code "validation_error", details: { field: string; message: string }[]
```
Paginated lists: **Page[T]** `{ items: T[]; total: number; limit: number; offset: number }` (query `?limit=&offset=`, default 50/0, max 200).

---

## 0. Enumerations (`backend/app/models/enums.py`)

| Name | Values |
|---|---|
| Role | `patient` `doctor` `caregiver` `admin` |
| DoctorVerification | `pending` `verified` `rejected` |
| CenterVerification | `synthetic_demo` `unverified` `verified` `rejected` |
| CenterType | `public_hospital` `private_clinic` `primary_care_center` `medical_office` `laboratory` `imaging_center` |
| ServiceType | `consultation` `laboratory_test` `imaging` `follow_up_program` `other` |
| PreferenceCode | `public_transport` `wheelchair_access` `telemedicine` `cnam_convention` `parking` `language_ar` `language_fr` `language_en` |
| DocumentCategory | `medical_report` `lab_result` `prescription` `exam_report` `other` |
| TextSource | `none` `manual` `pdf_text` `ocr` |
| OcrStatus | `not_needed` `done` `unavailable` `failed` `no_text_found` |
| ConsultationStatus | `planned` `done` `cancelled` |
| RecordSource | `patient` `clinician` |
| CarePlanStatus | `active` `completed` `cancelled` |
| AppointmentStatus | `planned` `confirmed` `done` `cancelled` `missed` |
| AppointmentKind | `patient_recorded` `simulated_demo` |
| PreparationStatus | `draft` `ready` |
| PrepOrigin | `patient` `document` `consultation` `ai` |
| GrantStatus (computed) | `active` `expired` `revoked` |
| AIKind | `navigator` `document_summary` `consultation_prep` |
| AIStatus | `ok` `invalid_output` `unavailable` `timeout` `error` |
| AuditOutcome | `success` `denied` `error` |
| Language | `fr` `en` `ar` |

---

## 1. Health & AI status

| Method | Path | Auth | Response |
|---|---|---|---|
| GET | `/health` | public | **HealthOut** `{status:"ok", database:"ok"\|"error", version:string, environment:string}` |
| GET | `/ai/status` | any role | **AIStatusOut** `{ollama_reachable:boolean, model:string, model_available:boolean, ollama_version:string\|null, message:string}` |

## 2. Authentication & account (`api/auth.py`, `api/users.py`)

| Method | Path | Auth | Body | Response / errors |
|---|---|---|---|---|
| POST | `/auth/register` | public | **RegisterIn** | 201 **TokenOut** · 409 `email_already_registered` · 422 |
| POST | `/auth/login` | public | **LoginIn** | **TokenOut** · 401 `invalid_credentials` · 403 `account_disabled` · 429 `too_many_attempts` |
| POST | `/auth/logout` | any | – | 204 — revokes **all** of the user's tokens (token_version bump): other tabs/devices get 401 |
| GET | `/auth/me` | any | – | **UserOut** |
| PATCH | `/users/me` | any | **UserUpdate** | **UserOut** |
| POST | `/users/me/password` | any | **PasswordChangeIn** | 204 · 400 `invalid_current_password` · 429 `too_many_attempts` (all existing tokens become invalid: log in again) |
| DELETE | `/users/me` | patient, caregiver | **AccountDeleteIn** `{password}` | 204 (deletes the account and, for patients, all their data and files) · 400 `invalid_current_password` · 429 `too_many_attempts` |

Login throttling: `LOGIN_MAX_ATTEMPTS` failures per e-mail (4× that per client IP) within `LOGIN_LOCKOUT_MINUTES`
→ further attempts get 429 `too_many_attempts` with a `Retry-After` header and `details.retry_after_seconds`.
A failed login on an existing account is audited with that account as actor (visible in its `/audit/mine`).

```ts
RegisterIn   { email; password /*10–72 bytes, ≥1 letter & ≥1 digit*/; full_name /*2–120*/;
               role: "patient"|"doctor"|"caregiver"; phone?: string|null; preferred_language?: Language;
               specialty_code?: string|null /*required when role=doctor*/; license_number?: string|null }
LoginIn      { email; password }
TokenOut     { access_token; token_type: "bearer"; expires_in: number /*seconds*/; user: UserOut }
UserOut      { id; email; full_name; role: Role; is_active; phone: string|null; preferred_language: Language;
               created_at; last_login_at: string|null;
               patient_profile: PatientProfileOut|null; doctor_profile: DoctorProfileOut|null }
PatientProfileOut { birth_year: number|null; governorate: string|null; city: string|null; accessibility_needs: PreferenceCode[] }
DoctorProfileOut  { specialty_code: string|null; specialty_name: string|null; license_number: string|null;
                    verification_status: DoctorVerification; verified_at: string|null;
                    practice_center_id: number|null; practice_center_name: string|null }
UserUpdate   { full_name?; phone?; preferred_language?; patient_profile?: Partial<PatientProfileOut> }
PasswordChangeIn { current_password; new_password }
```

## 3. Healthcare directory (`api/directory.py`) — any signed-in role

| Method | Path | Query | Response |
|---|---|---|---|
| GET | `/directory/centers` | `governorate, city, specialty (code), service_type, center_type, wheelchair (bool), public_transport (bool), telemedicine (bool), cnam (bool), language (ar\|fr\|en), q (name/address text), verification (CenterVerification), limit, offset` | **Page[CenterOut]** (active centres only) |
| GET | `/directory/centers/{center_id}` | – | **CenterOut** · 404 `center_not_found` |
| GET | `/directory/specialties` | – (**public**: needed by the registration form) | **SpecialtyOut[]** |
| GET | `/directory/governorates` | – (**public**) | **GovernorateOut[]** (24, reference coordinates) |

```ts
SpecialtyOut   { code; name_fr; name_en; name_ar }
GovernorateOut { name; name_ar; latitude; longitude }
ServiceOut { id; center_id; specialty_code; specialty_name; name; service_type: ServiceType; description: string|null;
             telemedicine_available: boolean|null; appointment_required: boolean|null;
             availability_info: string|null; availability_verified_at: string|null; is_active }
CenterOut  { id; name; center_type: CenterType; governorate; city; address: string|null; phone: string|null; email: string|null;
             latitude: number|null; longitude: number|null; coordinates_are_approximate: boolean;
             languages: ("ar"|"fr"|"en")[]; wheelchair_accessible: boolean|null; public_transport_accessible: boolean|null;
             public_transport_info: string|null; parking_available: boolean|null; opening_hours: string|null;
             cnam_convention: boolean|null; cost_info: string|null;
             source: string; source_url: string|null; verification_status: CenterVerification;
             verified_at: string|null; verification_note: string|null; is_active: boolean;
             services: ServiceOut[]; created_at; updated_at }
```
`null` on a boolean attribute means **unknown** and must be displayed as "Information non disponible", never as "no".
Unknown filter values (governorate, specialty, language, type) → 422; blank parameters are ignored; rejected
centres are never returned by public endpoints.

## 4. AI Care Navigator (`api/navigator.py`) — patient

| Method | Path | Body | Response / errors |
|---|---|---|---|
| POST | `/navigator/search` | **NavigatorSearchIn** | **NavigatorResponse** · 503 `ai_unavailable` / `ai_model_missing` · 504 `ai_timeout` · 502 `ai_invalid_output` · 422 |

Exactly one of `query` (AI mode) or `criteria` (structured mode, no LLM) must be present.

```ts
NavigatorSearchIn { query?: string /*3–500 chars*/; criteria?: StructuredCriteriaIn }
StructuredCriteriaIn { specialty_code?: string|null; location?: string|null; preferences?: PreferenceCode[]; service_type?: ServiceType|null }

SearchCriteria {
  requested_service: string|null;        // French display name, e.g. "Cardiologie"
  requested_service_code: string|null;   // taxonomy code, e.g. "cardiology"
  location: string|null;                 // normalised display, e.g. "Tunis"
  location_resolved: boolean;
  governorates: string[];                // governorates actually searched
  preferences: PreferenceCode[];
  missing_information: { field: "service"|"location"; question: string }[];
  search_status: "ready"|"needs_more_information"|"out_of_scope";
}
MatchReason { criterion: "service"|"location"|PreferenceCode; matched: boolean|null /*null = unknown in directory*/;
              label: string; evidence: string|null /*the stored value that justifies it*/ }
NavigatorResult { center: CenterOut; matched_service_ids: number[]; match_reasons: MatchReason[];
                  score: number; distance_km: number|null; in_requested_location: boolean }
Notice { code: string; level: "info"|"warning"|"safety"; message: string }
AIMeta { model: string; prompt_version: string; latency_ms: number }
NavigatorResponse { mode: "ai"|"structured"; interaction_id: number|null; criteria: SearchCriteria;
                    results: NavigatorResult[]; nearby_results: NavigatorResult[]; notices: Notice[]; ai: AIMeta|null }
```
No search runs when the service is unknown or the request is out of scope; when the service is known but the place
is missing/unrecognised, results are nationwide and `search_status` is `needs_more_information`. `interaction_id`
is null in structured mode.
Notice codes used: `synthetic_data`, `no_verified_match`, `nearby_results`, `availability_not_verified`,
`emergency_info` (level `safety`, always present), `no_diagnosis`, `first_line_suggestion`, `out_of_scope`,
`location_unresolved`.

## 5. Medical documents (`api/documents.py`, AI summary in `api/document_ai.py`) — patient (owner)

| Method | Path | Body | Response / errors |
|---|---|---|---|
| GET | `/documents` | query `category, q, consultation_id` | **DocumentOut[]** (newest first) |
| POST | `/documents` | multipart: `file`*, `title`*, `category`*, `document_date`, `notes`, `consultation_id`, `manual_text` | 201 **DocumentDetailOut** · 413 `file_too_large` · 415 `unsupported_file_type` · 422 `invalid_file` |
| GET | `/documents/{id}` | – | **DocumentDetailOut** · 404 `document_not_found` |
| PATCH | `/documents/{id}` | **DocumentUpdate** | **DocumentDetailOut** (changing `text_content` sets `text_source="manual"` and clears `ai_summary`) |
| DELETE | `/documents/{id}` | – | 204 (file + grant links removed) |
| GET | `/documents/{id}/file` | query `disposition=inline\|attachment` | binary (decrypted) |
| POST | `/documents/{id}/extract-text` | – | **DocumentDetailOut** (re-runs PDF text / OCR) |
| POST | `/documents/{id}/summarize` | – | **DocumentDetailOut** with `ai_summary` · 409 `no_text_available` · AI errors as §4 |

Accepted files: PDF, JPEG, PNG, WEBP (checked by magic bytes, not by extension), max `MAX_UPLOAD_MB` (default 10).
An upload whose declared size is already too large gets 413 `file_too_large` before the body is parsed; above a
hard 52 MiB ceiling Starlette answers with a plain-text 413. `disposition` defaults to `inline`. Text extraction is
capped (100 text pages, 10 OCR pages, 200 000 characters).

```ts
DocumentOut { id; patient_id; title; category: DocumentCategory; document_date: string|null; notes: string|null;
              original_filename; mime_type; size_bytes; sha256; text_source: TextSource; ocr_status: OcrStatus;
              has_text: boolean; consultation_id: number|null; has_ai_summary: boolean; created_at; updated_at }
DocumentDetailOut extends DocumentOut { text_content: string|null; ai_summary: DocumentAISummary|null }
DocumentUpdate { title?; category?; document_date?; notes?; consultation_id?; text_content? }
GroundedItem { text: string; quote: string }      // quote = verbatim excerpt verified in the document text
DocumentAISummary { summary: string; key_points: GroundedItem[]; dates: GroundedItem[]; limitations: string[];
                    grounding: { items_total: number; items_verified: number; items_rejected: number };
                    model: string; prompt_version: string; generated_at: string; disclaimer: string }
```

## 6. Consultation preparation (`api/preparations.py`) — patient (owner)

| Method | Path | Body | Response / errors |
|---|---|---|---|
| GET | `/preparations` | – | **PreparationOut[]** |
| POST | `/preparations` | **PreparationCreate** | 201 **PreparationOut** (status `draft`, no AI call) · 404 if a referenced document/consultation is not the patient's |
| GET | `/preparations/{id}` | – | **PreparationOut** |
| PATCH | `/preparations/{id}` | **PreparationUpdate** | **PreparationOut** |
| DELETE | `/preparations/{id}` | – | 204 |
| POST | `/preparations/{id}/generate` | query `overwrite=false` | **PreparationOut** with `ai_draft` (+ `content` initialised from it if empty or `overwrite=true`) · AI errors as §4 |

```ts
PrepSymptomIn { text /*2–300*/; started_on?: string|null; notes?: string|null }
PreparationInputs { reason?: string|null; symptoms: PrepSymptomIn[] /*≤15*/; questions: string[] /*≤15*/;
                    info_to_share: string[] /*≤15*/; document_ids: number[] /*≤10*/; consultation_ids: number[] /*≤10*/ }
// Reference ids given to the model: "R" (reason), "S1…" symptoms, "Q1…" questions, "I1…" info_to_share,
// "D<document_id>", "C<consultation_id>".
PrepItem { id: string; text: string; origin: PrepOrigin; refs: string[]; quote: string|null; edited: boolean }
PreparationContent { summary: string; reason: PrepItem|null; symptoms: PrepItem[]; history: PrepItem[];
                     questions: PrepItem[]; to_communicate: PrepItem[]; gaps: PrepItem[] }
PreparationValidation { items_total: number; items_rejected: number; warnings: string[] }
PreparationOut { id; patient_id; title; appointment_id: number|null; status: PreparationStatus; inputs: PreparationInputs;
                 ai_draft: PreparationContent|null; content: PreparationContent|null; ai: AIMeta|null;
                 validation: PreparationValidation|null; generated_at: string|null; created_at; updated_at }
// Extra codes: 404 appointment_not_found / consultation_not_found, 409 preparation_empty /
// preparation_inputs_empty (nothing to organise), 422 duplicate item ids. PATCH provenance rule: the server keeps
// the stored origin of an existing item and sets edited=true when its text changes; new items are origin "patient".
// Patient inputs the model skipped are re-added verbatim to the AI draft.
PreparationCreate { title /*2–200*/; appointment_id?: number|null; inputs: PreparationInputs }
PreparationUpdate { title?; appointment_id?; inputs?; content?: PreparationContent; status?: PreparationStatus }
```

## 7. Care continuity (`api/consultations.py`, `api/care.py`) — patient (owner)

| Method | Path | Body | Response |
|---|---|---|---|
| GET / POST | `/consultations` | **ConsultationCreate** | **ConsultationOut[]** / 201 **ConsultationOut** |
| GET / PATCH / DELETE | `/consultations/{id}` | **ConsultationUpdate** | **ConsultationOut** / 204 |
| GET / POST | `/care-plans` | **CarePlanCreate** | **CarePlanOut[]** / 201 |
| PATCH / DELETE | `/care-plans/{id}` | **CarePlanUpdate** | **CarePlanOut** / 204 — patients may change only `status` of clinician-authored items and may delete only their own items (403 `clinician_item_readonly`) |
| GET / POST | `/appointments` | query `upcoming=true` / **AppointmentCreate** | **AppointmentOut[]** / 201 |
| PATCH / DELETE | `/appointments/{id}` | **AppointmentUpdate** | **AppointmentOut** / 204 |
| GET / POST | `/reminders` | query `include_done=false` / **ReminderCreate** | **ReminderOut[]** / 201 |
| PATCH / DELETE | `/reminders/{id}` | **ReminderUpdate** | **ReminderOut** / 204 |
| GET | `/care/timeline` | – | **TimelineEvent[]** (ascending by date) |

```ts
ConsultationOut { id; patient_id; doctor_id: number|null; doctor_name: string|null; center_id: number|null; center_name: string|null;
                  provider_name: string|null; specialty_code: string|null; consulted_at; reason: string|null; notes: string|null;
                  outcome_summary: string|null; status: ConsultationStatus; source: RecordSource; is_simulated: boolean;
                  document_ids: number[]; created_at; updated_at }
ConsultationCreate { consulted_at; provider_name?; specialty_code?; center_id?; reason?; notes?; outcome_summary?; status? }
CarePlanOut { id; patient_id; consultation_id: number|null; author_id; author_name; author_role: "doctor"|"patient";
              title; instructions; follow_up_date: string|null; status: CarePlanStatus; created_at; updated_at }
CarePlanCreate { title /*2–200*/; instructions /*1–2000*/; follow_up_date?; consultation_id?; status? }
AppointmentOut { id; patient_id; care_plan_id: number|null; center_id: number|null; center_name: string|null;
                 provider_name: string|null; specialty_code: string|null; scheduled_at; status: AppointmentStatus;
                 kind: AppointmentKind; notes: string|null; created_at; updated_at }
AppointmentCreate { scheduled_at; provider_name?; center_id?; specialty_code?; care_plan_id?; notes?; status? }
ReminderOut { id; title; remind_at; appointment_id: number|null; care_plan_id: number|null; is_done: boolean; created_at; updated_at }
ReminderCreate { title /*2–200*/; remind_at; appointment_id?; care_plan_id? }
TimelineEvent { type: "consultation"|"follow_up"|"appointment"|"reminder"|"document"; id: number; date: string;
                title: string; subtitle: string|null; status: string|null; origin: "patient"|"clinician"|"simulated" }
```
WASSEL CARE never books a real appointment: appointments are the patient's own organisation records
(`kind=patient_recorded`) or demo data (`simulated_demo`). The UI must say so.
Clinician-provided items are read-only for patients: for care plans authored by a doctor and consultations with
`source=clinician`, a patient may only change `status` (other edits or deletion → 403 `clinician_item_readonly`).

## 8. Sharing — patient side (`api/sharing.py`)

| Method | Path | Body | Response / errors |
|---|---|---|---|
| GET | `/sharing/doctors` | query `q` (≥2 chars) | **DoctorSearchItem[]** (verified doctors only) |
| GET | `/sharing/grants` | query `status` | **GrantOut[]** |
| POST | `/sharing/grants` | **GrantCreate** | 201 **GrantOut** · 404 `grantee_not_found` · 409 `grant_already_active` · 404 `document_not_found` |
| GET | `/sharing/grants/{id}` | – | **GrantOut** |
| PATCH | `/sharing/grants/{id}` | **GrantUpdate** | **GrantOut** · 409 `grant_not_active` |
| POST | `/sharing/grants/{id}/revoke` | – | **GrantOut** (status `revoked`) |

```ts
DoctorSearchItem { id; full_name; specialty_code: string|null; specialty_name: string|null; practice_center_name: string|null }
GrantCreate { grantee_id?: number|null; grantee_email?: string|null /*one of the two*/; document_ids: number[]; preparation_ids: number[];
              share_followup: boolean; can_download: boolean; can_add_careplan: boolean; expires_at?: string|null; purpose?: string|null }
GrantUpdate { document_ids?; preparation_ids?; share_followup?; can_download?; can_add_careplan?; expires_at?; purpose? }
GranteeOut { id; full_name; role: "doctor"|"caregiver"; specialty_name: string|null }
GrantOut { id; patient_id; patient_name; grantee: GranteeOut; purpose: string|null;
           documents: { id; title; category: DocumentCategory }[]; preparations: { id; title }[];
           share_followup; can_download; can_add_careplan; expires_at: string|null; revoked_at: string|null;
           status: GrantStatus; created_at; updated_at }
```
Grantee must be a **verified** doctor or a caregiver; `can_add_careplan` is only allowed for doctors.

## 9. Shared data — doctor / caregiver side (`api/shared.py`)

| Method | Path | Response / errors |
|---|---|---|
| GET | `/shared/patients` | **SharedPatientSummary[]** (patients with an active grant to me) |
| GET | `/shared/patients/{patient_id}` | **SharedPatientDetail** · 404 `no_active_grant` |
| GET | `/shared/patients/{patient_id}/documents` | **DocumentOut[]** (granted only) |
| GET | `/shared/documents/{document_id}` | **DocumentDetailOut** · 404 `document_not_found` (also when not granted) |
| GET | `/shared/documents/{document_id}/file` | binary · 403 `download_not_permitted` |
| GET | `/shared/patients/{patient_id}/preparations` | **PreparationOut[]** (granted + `ready` only; `ai_draft` and `inputs` omitted → null/empty) |
| GET | `/shared/preparations/{preparation_id}` | **PreparationOut** |
| GET | `/shared/patients/{patient_id}/followup` | **FollowUpOut** · 403 `followup_not_shared` |
| POST | `/shared/patients/{patient_id}/care-plans` | 201 **CarePlanOut** (doctor + `can_add_careplan`) · 403 `careplan_not_permitted` |
| GET | `/shared/access-history` | **AuditLogOut[]** (my own accesses, newest first, max 200) |

```ts
SharedPatientSummary { patient_id; full_name; birth_year: number|null; grant: GrantOut; document_count; preparation_count }
SharedPatientDetail  { patient_id; full_name; birth_year: number|null; governorate: string|null; city: string|null; grant: GrantOut }
FollowUpOut { consultations: ConsultationOut[]; care_plans: CarePlanOut[]; appointments: AppointmentOut[] }
```
Every successful per-patient read is audited (`shared.document.view`, `shared.document.download`,
`shared.preparation.view`, `shared.followup.view`, `shared.patient.view`) and every refusal is audited with outcome
`denied`; the `/shared/patients` list itself is not audited. No existence oracle: eligibility is checked first (unverified doctor → 403 for every id), then a
missing id and an id belonging to a patient who never granted you anything both answer 404
`document_not_found` / `preparation_not_found`. Only a former grantee (grant revoked or expired) gets 404
`no_active_grant`; a document outside an active grant answers 404 `document_not_found`. Grantees see shared preparations with `inputs`, `ai_draft` and `validation` emptied, and the
grant view lists only `ready` preparations. A past `expires_at`, or an edit that would leave nothing shared → 422.

## 10. Audit (`api/audit.py`)

| Method | Path | Auth | Response |
|---|---|---|---|
| GET | `/audit/mine` | any | **Page[AuditLogOut]** — events about my data (`patient_id = me`) or performed by me |

```ts
AuditLogOut { id; created_at; actor_id: number|null; actor_name: string|null; actor_role: Role|null; action: string;
              resource_type: string|null; resource_id: number|null; patient_id: number|null;
              outcome: AuditOutcome; details: Record<string, unknown>|null }
```
Audit `details` never contain medical content (ids, flags, reasons only).

## 11. Administration (`api/admin.py`) — admin only

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/admin/stats` | – | **AdminStats** |
| GET | `/admin/users` | query `role, q, is_active, limit, offset` | **Page[UserOut]** |
| PATCH | `/admin/users/{id}` | `{is_active: boolean}` | **UserOut** · 400 `cannot_modify_self` |
| POST | `/admin/doctors/{user_id}/verification` | **DoctorVerificationIn** `{status: "verified"\|"rejected", note?}` | **UserOut** |
| GET | `/admin/centers` | same filters as §3 + `include_inactive` | **Page[CenterOut]** |
| POST | `/admin/centers` | **CenterCreate** | 201 **CenterOut** |
| PUT | `/admin/centers/{id}` | **CenterUpdate** | **CenterOut** |
| DELETE | `/admin/centers/{id}` | – | 204 (soft: `is_active=false`) |
| POST | `/admin/centers/{id}/verification` | **CenterVerificationIn** `{verification_status, note?, source?, source_url?}` | **CenterOut** |
| POST | `/admin/centers/{id}/services` | **ServiceCreate** | 201 **ServiceOut** |
| PUT | `/admin/services/{id}` | **ServiceUpdate** | **ServiceOut** |
| DELETE | `/admin/services/{id}` | – | 204 (soft) |
| GET | `/admin/audit` | query `action, actor_id, patient_id, outcome, limit, offset` | **Page[AuditLogOut]** |

```ts
CenterCreate { name; center_type; governorate /*one of the 24*/; city; address?; phone?; email?; latitude?; longitude?;
               coordinates_are_approximate?; languages?; wheelchair_accessible?; public_transport_accessible?;
               public_transport_info?; parking_available?; opening_hours?; cnam_convention?; cost_info?;
               source /*required: where the information comes from*/; source_url?; verification_status? /*default "unverified"*/ }
CenterUpdate = CenterCreate & { languages: ...; verification_status: ...; is_active: boolean }
// full replacement (PUT): languages, verification_status and is_active are REQUIRED so an omitted field
// can never silently un-verify, re-activate or wipe a centre
ServiceCreate { specialty_code; name; service_type; description?; telemedicine_available?; appointment_required?;
                availability_info?; availability_verified?: boolean /*true → availability_verified_at = now*/ }
ServiceUpdate = ServiceCreate & { is_active?: boolean }
AdminStats { users_by_role: Record<Role, number>; doctors_pending_verification: number; centers_total: number;
             centers_by_verification: Record<CenterVerification, number>; services_total: number; documents_total: number;
             active_grants: number; ai_by_kind: { kind: AIKind; ok: number; failed: number; avg_latency_ms: number|null }[];
             audit_last_7_days: { date: string; total: number; denied: number }[]; generated_at: string }
```
Admins never receive medical content (document text, summaries, preparations) from any endpoint; user objects
returned to admins have `patient_profile: null`. Extra 404 codes: `user_not_found`, `doctor_not_found`,
`service_not_found`. Stats count active centres/services only; average AI latency covers successful calls; audit
days are Tunisia calendar days. Rejecting a doctor or a centre clears `verified_at` / verifier.
