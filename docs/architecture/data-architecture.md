# Data Architecture

WaselCare uses a single PostgreSQL 16 instance (`pgvector/pgvector:pg16`) divided into **isolated schemas per module** (`ADR-002`).

---

## 1. Schema Allocation Strategy

| PostgreSQL Schema | Owner Module | Core Tables |
|---|---|---|
| `iam` | Member 1 | `users`, `organizations`, `organization_memberships`, `care_team_memberships`, `patient_access_grants`, `consent_records` |
| `audit` | Member 1 | `audit_events` (append-only) |
| `patient_core` | Member 2 | `patients`, `patient_profiles`, `patient_identifiers`, `clinical_conditions`, `allergies`, `observations`, `encounters`, `clinical_notes`, `timeline_events` |
| `documents` | Member 2 | `documents`, `document_processing_jobs`, `extracted_facts`, `fact_reviews`, `source_references` |
| `medication` | Member 2 | `medication_statements`, `medication_case_links`, `prescriptions`, `prescription_lines`, `dispense_events`, `medication_review_flags` |
| `caregivers` | Member 2 | `caregiver_invitations` |
| `coordination` | Member 4 | `care_plans`, `care_tasks`, `appointments`, `referrals`, `test_order_references`, `notifications` |
| `condition_registry` | Member 1 | `condition_cases` |
| `cancer` | Member 5 | `cancer_cases`, `treatment_plans`, `chemo_cycles`, `treatment_sessions`, `cancer_symptom_reports`, `oncology_follow_ups` |
| `diabetes` | Member 7 | `diabetes_cases`, `diabetes_monitoring_plans`, `glucose_readings`, `hba1c_records`, `diabetes_symptom_reports`, `diabetes_follow_ups` |
| `ai_assistant` | Member 6 | `document_chunks` (with `pgvector` embedding column), `ai_generations`, `prompt_versions` |

> **Cross-Schema Integrity Rule:** Only anchor IDs (`patient_id`, `user_id`, `organization_id`, `document_id`, `condition_case_id`) are referenced across schemas as logical UUID foreign keys. Modules never issue cross-schema SQL JOINs in application queries.

---

## 2. Logical Entity-Relationship Diagram

```mermaid
erDiagram
    USER ||--o{ ORGANIZATION_MEMBERSHIP : "joins"
    ORGANIZATION ||--o{ ORGANIZATION_MEMBERSHIP : "employs"
    USER ||--o| PATIENT : "may claim"
    PATIENT ||--|| PATIENT_PROFILE : "has"
    PATIENT ||--o{ PATIENT_IDENTIFIER : "mapped_by"
    PATIENT ||--o{ CARE_TEAM_MEMBERSHIP : "cared_for_by"
    USER ||--o{ CARE_TEAM_MEMBERSHIP : "serves"
    PATIENT ||--o{ PATIENT_ACCESS_GRANT : "grants"
    USER ||--o{ PATIENT_ACCESS_GRANT : "receives"
    PATIENT ||--o{ CONSENT_RECORD : "immutable_history"
    PATIENT ||--o{ CAREGIVER_INVITATION : "invites"

    PATIENT ||--o{ CLINICAL_CONDITION : "has"
    PATIENT ||--o{ ALLERGY : "has"
    PATIENT ||--o{ OBSERVATION : "records"
    PATIENT ||--o{ ENCOUNTER : "attends"
    ENCOUNTER ||--o{ CLINICAL_NOTE : "contains"
    PATIENT ||--o{ DOCUMENT : "owns"
    DOCUMENT ||--o{ DOCUMENT_PROCESSING_JOB : "parsed_by"
    DOCUMENT ||--o{ EXTRACTED_FACT : "yields"
    EXTRACTED_FACT ||--o{ FACT_REVIEW : "reviewed_in"
    PATIENT ||--o{ TIMELINE_EVENT : "projects"

    PATIENT ||--o{ MEDICATION_STATEMENT : "takes"
    MEDICATION_STATEMENT ||--o{ MEDICATION_CASE_LINK : "linked_to_case"
    PATIENT ||--o{ PRESCRIPTION : "receives"
    PRESCRIPTION ||--o{ PRESCRIPTION_LINE : "contains"
    PRESCRIPTION_LINE ||--o{ DISPENSE_EVENT : "dispensed_as"
    PATIENT ||--o{ MEDICATION_REVIEW_FLAG : "flagged"

    PATIENT ||--o{ CONDITION_CASE : "enrolled_in"
    CONDITION_CASE ||--o| CANCER_CASE : "specializes"
    CONDITION_CASE ||--o| DIABETES_CASE : "specializes"
    CANCER_CASE ||--o{ TREATMENT_PLAN : "follows"
    TREATMENT_PLAN ||--o{ CHEMO_CYCLE : "contains"
    CHEMO_CYCLE ||--o{ TREATMENT_SESSION : "schedules"
    CANCER_CASE ||--o{ CANCER_SYMPTOM_REPORT : "logs"
    DIABETES_CASE ||--o| DIABETES_MONITORING_PLAN : "guided_by"
    DIABETES_CASE ||--o{ GLUCOSE_READING : "tracks"
    DIABETES_CASE ||--o{ HBA1C_RECORD : "tracks"

    PATIENT ||--o{ CARE_PLAN : "has"
    CARE_PLAN ||--o{ CARE_TASK : "contains"
    PATIENT ||--o{ APPOINTMENT : "schedules"
    PATIENT ||--o{ REFERRAL : "referred_via"
```

---

## 3. Provenance & Verification Metadata

Every clinical, document-derived, or coordination entity carries standard provenance fields (defined in [shared-schemas.md](../contracts/shared-schemas.md)):

- `id` (UUID)
- `patient_id` (UUID)
- `created_at`, `updated_at` (UTC ISO-8601), plus optional `effective_at`
- `recorded_by_user_id` + `recorded_by_role` + optional `organization_id`
- `source_type` (`ProvenanceSourceType`), `source_id` (e.g., `document_id`, `encounter_id`, `prescription_id`), and `source_reference_id` (page/text-span link)
- `verification_status` (`VerificationStatus`: `self_reported`, `ai_extracted`, `patient_confirmed`, `clinician_verified`, `rejected`)
- `data_category` (`DataCategory`) & `visibility` (`VisibilityScope`)

---

## 4. Unified Timeline Materialization (`ADR-006`)

Rather than executing expensive 10-table union queries across schemas at read time, `patient_core.timeline_events` maintains a **permission-tagged chronological projection**:

1. Domain modules (`patient_core`, `documents`, `medication`, `coordination`, `cancer`, `diabetes`) emit typed events whenever a timeline-worthy clinical event occurs.
2. `patient_core`'s timeline subscriber persists a `TimelineEvent` row containing:
   - `event_id`, `patient_id`, `event_time`, `event_type`, `title`, `summary_snippet`
   - `source_module`, `source_type`, `source_id`
   - `condition_case_id` (nullable — enables filtering by *All*, *Cancer*, *Diabetes*, or *Core*)
   - `data_category` & `verification_status`
3. When queried (`GET /api/v1/patients/{patient_id}/timeline`), Patient Core filters rows by the caller's authorized `data_categories` and optional `condition_case_id` / date range.
