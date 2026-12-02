# Implementation Plan — Member 2: Patient Core Backend

Implement WaselCare's longitudinal patient backend across the four Member 2 modules (`patient_core`, `documents`, `medication`, `caregivers`) using `app/shared/`, `PolicyEngine`, `ConsentService`, `AuditService`, and `EventBus` without modifying any files owned by Member 1 or other teammates.

> [!NOTE]
> **Already scaffolded in Chunk 1**:
> - [models.py](file:///d:/Hackathons%20and%20projects/ARIADNE/backend/app/modules/patient_core/models.py)
> - [schemas.py](file:///d:/Hackathons%20and%20projects/ARIADNE/backend/app/modules/patient_core/schemas.py)
> - [interfaces.py](file:///d:/Hackathons%20and%20projects/ARIADNE/backend/app/modules/patient_core/interfaces.py)

---

## 1. Strict Ownership & Boundary Constraints

- **Owned Code Paths**:
  - `backend/app/modules/patient_core/*` (Schema: `patient_core`)
  - `backend/app/modules/documents/*` (Schema: `documents`)
  - `backend/app/modules/medication/*` (Schema: `medication`)
  - `backend/app/modules/caregivers/*` (Schema: `caregivers`)
  - `docs/modules/patient-core/AGENT_GUIDE.md` & `docs/modules/medication-core/AGENT_GUIDE.md`
  - Member 2 module test suites under `backend/tests/{patient_core,documents,medication,caregivers}/`
- **Untouched Files (Owned by Member 1 / Teammates)**:
  - `backend/app/api/v1/router.py`, `backend/app/core/dependencies.py`, `backend/app/security/*`, `backend/app/shared/*`, `backend/app/events/*`, `backend/alembic/*`, `backend/tests/conftest.py`, `docs/contracts/*`.
- **No Cross-Module ORM Coupling**:
  - Zero cross-module `.models` imports (`backend/tests/architecture/test_module_boundaries.py`).
  - Cross-module interactions use `interfaces.py` Protocols, Pydantic DTOs, and `EventBus` domain events.
- **PolicyEngine & ConsentService Patient-Owner Wiring**:
  - `PolicyEngine` (`backend/app/security/policy.py`) currently falls back to `_default_patient_owner_resolver(patient_id) -> patient_id` until Phase 4 integration in `app/core/dependencies.py`.
  - Without altering Member 1's files, Member 2's module FastAPI dependencies will construct `PolicyEngine` and `ConsentService` with `patient_owner_resolver=patient_core_service.get_patient_owner_user_id` so real `Patient.id != User.id` and `provisional` (`user_id=None`) records enforce exact ownership and RBAC immediately.
- **EventBus Session Scoping**:
  - Member 2 event subscribers (`register_*_event_handlers`) will support both an explicit `session_factory` (for `TestClient` SQLite `:memory:` fixtures and production `get_session_factory()`) and a `ContextVar` active session fallback when events are dispatched synchronously during a request.

---

## 2. Chunk-by-Chunk Build Plan

### Chunk 1 — `patient_core` (Longitudinal Record, Encounters, Timeline Projection)
**Files to create/complete** under `backend/app/modules/patient_core/`:
- `models.py` *(done)*: `Patient`, `PatientProfile`, `PatientIdentifier`, `Allergy`, `ClinicalCondition`, `Observation`, `Encounter`, `ClinicalNote`, `TimelineEvent`.
- `schemas.py` *(done)*: Request/response DTOs, `ProvenanceMetadata` builder, `PatientSummaryDTO`, `ConfirmedFactPromotionInput`.
- `interfaces.py` *(done)*: `PatientCoreServiceProtocol`.
- `service.py`:
  - `create_patient`: Self-registration (`ActorRole.PATIENT` -> `profile_status="active"`, `409 DUPLICATE_RESOURCE` if user already owns a patient) and clinic provisional registration (`CLINIC_STAFF`/`CLINICIAN`/`ADMIN` -> `profile_status="provisional"`, one-time HMAC-SHA256 hashed `claim_code`, optional initial `CareTeamMembership` via `OrganizationServiceProtocol`, emits `PatientCreated` + `AuditEvent`).
  - `claim_provisional_patient`: Validates `ActorRole.PATIENT`, checks user does not already own a patient, verifies `claim_code_hash` & expiry, binds `user_id`, transitions to `"active"`, clears `claim_code_hash`, writes `AuditEvent`.
  - `get_patient_summary` & `update_profile`: Category-filtered summary (`profile`, `allergies`, `general_conditions`, `observations`, `encounters`); blocks `PHARMACIST` and `CAREGIVER` from profile edits.
  - CRUD for `Allergy`, `ClinicalCondition`, `Observation`, `Encounter` (clinician-authored), and `ClinicalNote`:
    - `ClinicalNote`: `ai_generation_id` notes start as `"draft"` (never auto-signed); explicit clinician sign sets `signature_status="signed"` + `signed_at` and emits `EncounterSigned`; any `PATCH`/`PUT` on a `"signed"`/`"amended"` note raises `400 INVALID_STATE_TRANSITION`; corrections use signed addenda (`parent_note_id`).
  - `TimelineEvent` projection & `events.py`:
    - Idempotent `record_timeline_event` keyed on `(patient_id, source_module, source_type, source_id, event_type)`.
    - Subscribers for `DocumentUploaded`, `FactConfirmed` (promotes `allergies`, `general_conditions`, `observations` with `SourceReferenceDTO`), `EncounterSigned`, `PrescriptionIssued`, `MedicationDispensed`, `CareTaskCreated`, `ConditionCaseActivated`, `ConditionMeasurementRecorded`, and `AIOutputReviewed`.
- `dependencies.py` & `router.py`:
  - `POST /patients`, `POST /patients/claim`, `GET /patients/{patient_id}/summary`, `PATCH /patients/{patient_id}/profile`, `GET/POST /patients/{patient_id}/allergies`, `/conditions`, `/observations`, `/encounters`, `GET/POST /encounters/{encounter_id}/notes`, `PATCH/PUT /encounters/{encounter_id}/notes/{note_id}`, `POST /encounters/{encounter_id}/notes/{note_id}/sign`, `GET /patients/{patient_id}/timeline`.
- **Tests** (`backend/tests/patient_core/`):
  - Unit tests: self vs provisional registration, one-time claim-code verification & invalidation, signed clinical note immutability + addendum flow, idempotent `TimelineEvent` upserts.
  - RBAC 403 tests: cross-patient read/write blocked, pharmacist blocked (`403 ACCESS_DENIED_SCOPE`), caregiver restricted to granted categories, unauthenticated/provisional profile probe blocked, patient blocked from authoring encounters/notes.
  - Contract tests for `PatientCoreServiceProtocol`.

---

### Chunk 2 — `documents` (Private Vault, Worker Queue & Fact Confirmation)
**Files to create** under `backend/app/modules/documents/`:
- `models.py`: `Document`, `DocumentProcessingJob`, `SourceReference`, `ExtractedFact`, `FactReview`.
- `storage.py`: `ObjectStorageProtocol` + `LocalPrivateObjectStorage` storing bytes under `settings.local_storage_path` with path-traversal guards and SHA-256 verification.
- `schemas.py`: Upload/job/extraction/review DTOs (`DocumentUploadResponseDTO`, `ExtractedFactDTO`, `FactReviewCreate`, `FactReviewDTO`, `ExtractedFactWithValueDTO`).
- `interfaces.py`: `DocumentVaultServiceProtocol` (`claim_next_queued_job`, `read_document_bytes`, `submit_extraction_results`, `mark_job_failed`, `get_extracted_fact`).
- `service.py`, `dependencies.py`, `router.py`:
  - `POST /patients/{patient_id}/documents` (`multipart/form-data`, `202 Accepted`): enforces max upload size (`413 DOCUMENT_TOO_LARGE`), MIME + magic-byte allowlist (`PDF`, `PNG`, `JPEG` -> `415 UNSUPPORTED_MEDIA_TYPE`), persists private file + `Document` + `DocumentProcessingJob(status="queued")`, emits `DocumentUploaded`, logs `AuditEvent`.
  - `GET /patients/{patient_id}/documents` & `GET /documents/{document_id}/extractions` (paginated, RBAC-checked).
  - `GET /documents/{document_id}/download`: RBAC + consent check via `PolicyEngine.authorize(..., action="documents.download")` + `AuditEvent(action="document.download")`, streams private bytes with `Cache-Control: no-store`.
  - `POST /extractions/{fact_id}/review`: restricts to `PATIENT` (`patient_confirmed`) and `CLINICIAN` (`clinician_verified`); appends immutable `FactReview` without overwriting original `extracted_value_json`; emits `FactConfirmed` on confirm/correct -> `patient_core`/`medication` promote fact with `SourceReferenceDTO`.
  - Worker methods in `DocumentVaultService`: atomic job claiming (`with_for_update(skip_locked=True)` on Postgres, safe fallback on SQLite), `submit_extraction_results` enforcing initial `review_status="ai_extracted"`, and `mark_job_failed`.
- **Tests** (`backend/tests/documents/`):
  - Unit tests: magic-byte/MIME validation (`415`), size limit (`413`), worker lifecycle (`queued -> processing -> completed/failed`), non-destructive `FactReview` preserving original `extracted_value_json`, `FactConfirmed` promotion into `patient_core`.
  - RBAC 403/401 tests: unauthenticated download (`401`), cross-patient/unrelated clinician/pharmacist download (`403`), clinic staff/caregiver/pharmacist blocked from `FactReview` (`403`).
  - Contract tests for `DocumentVaultServiceProtocol`.

---

### Chunk 3 — `medication` (Statements, Multi-Condition Links, Prescriptions & Dispensing)
**Files to create** under `backend/app/modules/medication/`:
- `models.py`: `MedicationStatement`, `MedicationCaseLink`, `Prescription`, `PrescriptionLine`, `DispenseEvent`, `MedicationReviewFlag`.
- `schemas.py`: Medication, multi-condition link, prescription creation (`PrescriptionCreatedDTO` returning one-time `verification_code`), least-privilege `PharmacyPrescriptionDTO`, `DispenseEventCreate`/`DTO`, and `MedicationReviewFlagDTO`.
- `interfaces.py`: `MedicationServiceProtocol` (`create_signed_prescription`, `verify_prescription_for_pharmacy`, `record_dispense_event`, `list_active_medications`).
- `service.py`, `events.py`, `dependencies.py`, `router.py`:
  - `GET/POST /patients/{patient_id}/medications` & `POST /medications/{medication_id}/case-links`: single `MedicationStatement` linked to N `condition_case_id` rows via `MedicationCaseLink` without duplicating medication rows; flags potential duplicate active therapy non-diagnostically via `MedicationReviewFlag`.
  - `GET/POST /patients/{patient_id}/prescriptions`: `POST` restricted to `ActorRole.CLINICIAN`; generates HMAC-SHA256 `verification_code_hash`, creates `Prescription(status="signed")` + lines + reconciled `MedicationStatement`, emits `PrescriptionIssued`.
  - `POST /pharmacy/prescriptions/verify`: `ActorRole.PHARMACIST` with active `PHARMACY` org only; verifies `(prescription_id, verification_code)` hash and validity; writes `AuditEvent`; returns `PharmacyPrescriptionDTO` strictly containing prescription lines, remaining quantities, prescriber/org names, patient initials only (`PatientCoreServiceProtocol.get_patient_initials`), and severe drug allergy warning (`get_severe_allergy_substances`) — zero conditions/notes/timeline.
  - `POST /prescriptions/{prescription_id}/dispense-events`: `ActorRole.PHARMACIST` only; requires valid `verification_code`; prevents over-dispensing (`400 VALIDATION_ERROR`) and cancelled/expired dispensing (`400 INVALID_STATE_TRANSITION`); supports idempotency key (`409 DUPLICATE_RESOURCE`); transitions `signed -> partially_dispensed -> dispensed`; emits `MedicationDispensed`.
  - Subscribes to `FactConfirmed` for `fact_category="medications"` promotion.
- **Tests** (`backend/tests/medication/`):
  - Unit tests: multi-condition `MedicationCaseLink` without row duplication, partial (`30/90` -> `partially_dispensed`) then full (`60/90` -> `dispensed`) dispensing math, over-dispense (`91/90` -> `400`), wrong verification code (`403`).
  - RBAC 403 tests: patient blocked from issuing Rx (`403`), pharmacist blocked from `GET /patients/{id}/medications` and `GET /patients/{id}/prescriptions` (`403`), `PharmacyPrescriptionDTO` field-leak check.
  - Contract tests for `MedicationServiceProtocol`.

---

### Chunk 4 — `caregivers`, Documentation Sync & Full Verification
**Files to create/update**:
- `backend/app/modules/caregivers/`:
  - `models.py`: `CaregiverInvitation`.
  - `schemas.py`, `service.py`, `events.py`, `dependencies.py`, `router.py`:
    - `POST /patients/{patient_id}/caregivers/invitations` & `GET /patients/{patient_id}/caregivers/invitations`: `ActorRole.PATIENT` only; rejects `"full_access"` / wildcard scopes (`400 VALIDATION_ERROR`); stores hashed single-use token; writes `AuditEvent`.
    - `POST /caregivers/invitations/{token}/accept`: authenticates user, enforces single-use & expiry, calls Member 1's `ConsentService.create_grant(...)` (wired with `patient_owner_resolver`) to create `iam.PatientAccessGrant(grant_type="caregiver_delegation")` + `ConsentRecord("granted")`.
    - `GET /caregivers/patients/{patient_id}/summary`: delegated caregiver summary filtered strictly by `PolicyEngine.authorize` (`DataCategory` + `permitted_actions`).
    - Subscribes to `ConsentRevoked` to mark linked invitations revoked.
- `backend/tests/caregivers/`:
  - Unit & RBAC tests: single-use & expired invitation tokens, wildcard scope rejection, caregiver views granted summary/categories only (`200`), ungranted category blocked (`403`), patient revokes grant via Member 1 endpoint -> caregiver immediately blocked (`403 CONSENT_REVOKED_OR_EXPIRED`).
- Update Section 15 (*Current Implementation Status*) in:
  - [patient-core/AGENT_GUIDE.md](file:///d:/Hackathons%20and%20projects/ARIADNE/docs/modules/patient-core/AGENT_GUIDE.md)
  - [medication-core/AGENT_GUIDE.md](file:///d:/Hackathons%20and%20projects/ARIADNE/docs/modules/medication-core/AGENT_GUIDE.md)

---

## 3. Verification Plan

1. **Test Environment Note**: Local Python 3.13 already has `fastapi`, `sqlalchemy`, `pydantic`, `argon2-cffi`, `httpx`, `pytest`, and `ruff`, while `PyJWT`, `python-multipart`, and `mypy` are missing from global site-packages. To run tests cleanly without mutating repo files, I will create a gitignored `backend/.venv` (`--system-site-packages`) or install the missing backend dependencies when running the suite (asking permission before any network/pip command).
2. **Automated Verification After Each Chunk & At Completion**:
   - Module unit, RBAC 403, and protocol contract tests: `pytest tests/patient_core tests/documents tests/medication tests/caregivers -v`
   - Architecture & platform regression checks (using SQLite `:memory:` via test fixtures without editing Member 1's `conftest.py`): `pytest tests/architecture tests/contracts tests/security tests/integration -v`
   - Lint & formatting check: `ruff check app/modules/patient_core app/modules/documents app/modules/medication app/modules/caregivers tests/patient_core tests/documents tests/medication tests/caregivers`
   - Note: Live PostgreSQL + Alembic revision generation remains for Phase 4 coordination with Member 1 (`docs/team/ownership-map.md` Touchpoint 2).
