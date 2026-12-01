# Assignment: Member 2 — Patient Core Backend

---

## 1. Developer Mission
Build the authoritative longitudinal backend for every patient in WaselCare: patient profile & medical history, the event-driven unified timeline projection, the private Document Vault & human fact-review workflow, the Medication & Prescription/Dispensing data core, and Caregiver invitation orchestration.

---

## 2. Exact Scope
- `patient_core`: `Patient` (claimable by `User`), `PatientProfile`, `PatientIdentifier`, `ClinicalCondition`, `Allergy`, `Observation`, `Encounter`, `ClinicalNote` (with immutable signed state), and `TimelineEvent` materialized projection + domain event subscribers.
- `documents`: Upload validation, private storage adapter (`ObjectStorageProtocol`), `Document`, `DocumentProcessingJob` queue state, `SourceReference`, `ExtractedFact`, `FactReview` confirmation/rejection endpoints, and authorized download streaming.
- `medication`: `MedicationStatement`, `MedicationCaseLink` (multi-condition linking), `Prescription`, `PrescriptionLine`, `DispenseEvent`, `MedicationReviewFlag`, and scoped pharmacy prescription verification service.
- `caregivers`: `CaregiverInvitation` creation, acceptance, and delegated summary/task filtering built over Member 1's `ConsentService`.
- **Out of scope**: Auth/JWT/RBAC internals & `condition_registry` (Member 1), Patient Frontend JSX (Member 3), Care Plans/Appointments/Doctor BFF (Member 4), Cancer module (Member 5), OCR/LLM parsing logic (Member 6), Diabetes module (Member 7).

---

## 3. Owned Files and Directories
- **Backend**:
  - `backend/app/modules/patient_core/*`
  - `backend/app/modules/documents/*`
  - `backend/app/modules/medication/*`
  - `backend/app/modules/caregivers/*`
- **Docs**:
  - `docs/modules/patient-core/AGENT_GUIDE.md`
  - `docs/modules/medication-core/AGENT_GUIDE.md`

---

## 4. Modules Responsible For
- `patient_core` (Schema: `patient_core`)
- `documents` (Schema: `documents` — Vault, Job Queue & Fact Confirmation)
- `medication` (Schema: `medication`)
- `caregivers` (Schema: `caregivers`)

---

## 5. Dependencies on Teammates
- **Depends on Member 1**: `ActorContext`, `PolicyEngine.authorize`, `ConsentService`, `AuditService`, `EventBus`, base schemas (`app/shared/`). *(Mock locally via stub dependencies until Member 1 lands Phase 2 Foundation.)*
- **Consumed by Member 3**: Patient profile, timeline, document upload/download/review, medication list, caregiver invitations APIs.
- **Consumed by Member 4**: `PatientCoreService` (doctor brief), `MedicationService` (prescribe & pharmacy verify/dispense).
- **Consumed by Members 5 & 7**: Timeline event projection (`ConditionMeasurementRecorded`) & `MedicationCaseLink` for Cancer (M5) and Diabetes (M7).
- **Consumed by Member 6**: `DocumentVaultService` (read private file bytes & submit `ai_extracted` facts) & `PatientCoreService` (permitted patient context for RAG/summaries).

---

## 6. Interfaces You Must Implement
1. `PatientCoreServiceProtocol` (`patient_core/interfaces.py`):
   - `get_patient_summary(patient_id, allowed_categories) -> PatientSummaryDTO`
   - `get_timeline(patient_id, allowed_categories, condition_case_id=None, ...)`
   - `record_timeline_event(...)` (also wired to `EventBus` subscribers!)
2. `DocumentVaultServiceProtocol` (`documents/interfaces.py`):
   - `claim_next_queued_job(...) -> DocumentProcessingJobDTO | None`
   - `read_document_bytes(document_id) -> tuple[bytes, str]` (internal worker use)
   - `submit_extraction_results(document_id, job_id, facts, references) -> None`
   - `mark_job_failed(job_id, error_code) -> None`
3. `MedicationServiceProtocol` (`medication/interfaces.py`):
   - `create_signed_prescription(...) -> PrescriptionCreatedDTO`
   - `verify_prescription_for_pharmacy(prescription_id, verification_code, pharmacy_org_id) -> PharmacyPrescriptionDTO`
   - `record_dispense_event(...) -> DispenseEventDTO`

---

## 7. Forbidden Changes Without Agreement
- Do NOT implement OCR/PyMuPDF/LLM extraction inside `documents/` (that belongs to Member 6 under `app/ai/document_intelligence/`).
- Do NOT edit `app/security/`, `app/shared/`, `coordination/`, `cancer/`, or `diabetes/`.
- Do NOT query `iam.*` or `condition_registry.*` tables directly in SQL.

---

## 8. Suggested Implementation Order
1. `patient_core` core entities (`Patient`, `PatientProfile`, `Allergy`, `ClinicalCondition`, `Observation`) + CRUD endpoints + unit/RBAC tests.
2. `patient_core` `Encounter`, `ClinicalNote` (enforcing immutability once signed), and `TimelineEvent` projection table + event subscribers.
3. `documents` private local storage adapter, upload (`202 Accepted` + `DocumentUploaded`), authorized download stream, `ExtractedFact` & `FactReview` confirmation flow (promoting confirmed facts to Core).
4. `medication` `MedicationStatement` + `MedicationCaseLink` + `Prescription` / `PrescriptionLine` + `verify_prescription_for_pharmacy` + `DispenseEvent` (partial/full) + reconciliation.
5. `caregivers` invitation workflow integrating with Member 1's `ConsentService`.

---

## 9. Tests You Must Provide
- Unit tests for: provisional patient claiming, signed clinical note immutability, non-destructive `FactReview` preserving original extraction, partial -> full prescription dispensing quantity math, multi-condition `MedicationCaseLink` without row duplication.
- RBAC negative tests: unauthorized clinician, pharmacist requesting patient history/timeline (must return 403), caregiver accessing ungranted category, unauthenticated document download.
- Contract tests matching `PatientCoreServiceProtocol`, `DocumentVaultServiceProtocol`, and `MedicationServiceProtocol`.

---

## 10. Definition of Done
- All endpoints in `patient_core`, `documents`, `medication`, and `caregivers` match `docs/contracts/api-contracts.md`.
- Domain events reliably project onto `TimelineEvent` without duplicates.
- Worker interface tested end-to-end with synthetic PDFs & Member 6's pipeline.
- Both `AGENT_GUIDE.md` files updated to reflect live status and test coverage.
