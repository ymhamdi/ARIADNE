# Internal Domain Event Contracts

Events flow through `backend/app/events/` (owned by Member 1). Events carry **identifiers and minimal classification metadata—NEVER bulk medical payloads or raw PHI**—so subscribers stay decoupled and respect permission boundaries.

---

## 1. Base Event Envelope (`DomainEvent`)

```json
{
  "event_id": "uuid",
  "event_name": "DocumentUploaded",
  "event_version": "1.0",
  "occurred_at": "2026-12-01T10:15:30Z",
  "producer_module": "documents",
  "actor_user_id": "uuid",
  "actor_role": "patient",
  "patient_id": "uuid",
  "correlation_id": "request-id-string",
  "payload": {}
}
```

---

## 2. Canonical Event Catalog

| Event Name | Producer | Consumers | Payload Fields | Effect |
|---|---|---|---|---|
| `PatientCreated` | `patient_core` (M2) | `audit` (M1), `coordination` (M4) | `patient_id`, `profile_status` | Logs registration; initializes patient welcome context |
| `DocumentUploaded` | `documents` (M2) | `patient_core` timeline (M2), `workers` (M6) | `document_id`, `job_id`, `document_type`, `uploaded_by_user_id` | Adds timeline entry; triggers async OCR & extraction job |
| `DocumentProcessingFailed` | `ai/doc_intel` (M6) | `documents` (M2), `coordination` (M4) | `document_id`, `job_id`, `error_code` | Marks job failed/manual review; surfaces non-blocking alert |
| `FactsExtracted` | `ai/doc_intel` (M6) | `documents` (M2), `ai/rag` (M6) | `document_id`, `job_id`, `fact_count`, `chunk_ready` | Exposes candidate facts for human review; indexes RAG chunks |
| `FactConfirmed` | `documents` (M2) | `patient_core` (M2), `medication` (M2), `coordination` (M4), `condition_registry` (M1) | `fact_id`, `document_id`, `fact_category`, `reviewer_user_id`, `verification_status` | Promotes confirmed structured fact into Patient Core, the medication list, a care task or Condition Case |
| `EncounterSigned` | `patient_core` (M2) | `patient_core` timeline (M2) | `encounter_id`, `note_id`, `clinician_user_id`, `organization_id` | Projects signed consultation event onto unified timeline |
| `PrescriptionIssued` | `medication` (M2) | `patient_core` timeline (M2), `coordination` (M4) | `prescription_id`, `prescriber_user_id`, `organization_id`, `line_count` | Projects Rx event; makes verification token active |
| `MedicationDispensed` | `medication` (M2) | `patient_core` timeline (M2) | `prescription_id`, `dispense_id`, `pharmacy_org_id`, `dispense_type` | Updates reconciled medication timeline & care team visibility |
| `CareTaskCreated` | `coordination` (M4) | `patient_core` timeline (M2), `coordination` notifications (M4) | `care_task_id`, `care_plan_id`, `due_at`, `assigned_to_user_id`, `condition_case_id` | Projects follow-up task; schedules reminder |
| `ConditionCaseActivated` | `condition_registry` (M1) | `patient_core` timeline (M2), `diabetes` (M7) & `cancer` (M5) backfill | `condition_case_id`, `module_type`, `lead_clinician_id`, `verification_status` (optional, additive: `clinician_verified` default, `patient_confirmed` when the patient confirmed a diagnosis from their own document) | Records activation of Cancer or Diabetes journey |
| `ConditionMeasurementRecorded` | `cancer` (M5) / `diabetes` (M7) | `patient_core` timeline (M2), `ai/coordination` (M6) | `condition_case_id`, `module_type`, `record_type`, `record_id`, `effective_at`, `verification_status` | Appends condition event to unified timeline with `condition_case_id` tag |
| `ConsentRevoked` | `security` (M1) | `caregivers` (M2), `ai/rag` (M6), `audit` (M1) | `grant_id`, `grantee_user_id`, `grantee_org_id`, `grant_type` | Immediately invalidates scoped access & active AI session caches |
| `AIOutputReviewed` | `ai` (M6) | `audit` (M1), `patient_core` timeline (M2) | `generation_id`, `capability_name`, `ai_status`, `reviewer_user_id` | Logs approval/rejection of handover or summary draft |

---

## 3. Handler Idempotency Rule

Every event subscriber MUST be **idempotent** by `(event_id, subscriber_name)` or natural upsert key (`source_module`, `source_id`) so replaying events during integration tests never creates duplicate `TimelineEvent` rows.
