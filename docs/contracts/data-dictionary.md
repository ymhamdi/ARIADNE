# Data Dictionary

Authoritative definition of key entities across WaselCare schemas.

---

## 1. Identity, Access & Audit (`iam`, `audit`) — Member 1

| Entity | Key Fields | Notes |
|---|---|---|
| `User` | `id`, `email`, `phone`, `password_hash`, `display_name`, `account_status`, `created_at` | Authentication identity only (no clinical demographics) |
| `Organization` | `id`, `name`, `org_type` (`OrganizationType`), `license_ref`, `city`, `status` | Clinic, hospital, pharmacy, lab |
| `OrganizationMembership` | `id`, `user_id`, `organization_id`, `role` (`ActorRole`), `status`, `joined_at` | Multi-org, multi-role support |
| `CareTeamMembership` | `id`, `patient_id`, `clinician_user_id`, `organization_id`, `relationship_role`, `start_at`, `end_at`, `status` | Active clinical care relationship |
| `PatientAccessGrant` | `id`, `patient_id`, `grantee_user_id`, `grantee_org_id`, `grant_type`, `permitted_actions[]`, `data_categories[]`, `purpose`, `valid_from`, `valid_until`, `status` | Single enforcement source for caregivers & shares (`ADR-003`) |
| `ConsentRecord` | `id`, `patient_id`, `grant_id`, `actor_user_id`, `decision` (`granted`/`modified`/`revoked`), `scope_snapshot`, `created_at` | Immutable append-only consent ledger |
| `AuditEvent` | `id`, `actor_user_id`, `actor_role`, `organization_id`, `patient_id`, `action`, `resource_type`, `resource_id`, `purpose`, `outcome` (`allowed`/`denied`), `request_id`, `created_at` | Append-only audit log |

---

## 2. Patient Core & Longitudinal Record (`patient_core`) — Member 2

| Entity | Key Fields | Notes |
|---|---|---|
| `Patient` | `id`, `user_id` (nullable unique), `claim_code_hash`, `profile_status` (`provisional`/`active`), `created_at` | Shared patient anchor across all modules (`ADR-004`) |
| `PatientProfile` | `patient_id` (PK/FK), `first_name`, `last_name`, `date_of_birth`, `sex_at_birth`, `blood_type`, `preferred_language`, `emergency_contact_name`, `emergency_contact_phone` | Separated from `iam.users` |
| `PatientIdentifier` | `id`, `patient_id`, `system`, `value`, `issuer_org_id` | External hospital/national/clinic dossier number |
| `ClinicalCondition` | `id`, `patient_id`, `label`, `icd_or_code`, `clinical_status`, `onset_date`, `linked_condition_case_id` (nullable), + provenance | General medical history entry |
| `Allergy` | `id`, `patient_id`, `substance`, `reaction`, `severity` (`mild`/`moderate`/`severe`/`unknown` when nobody stated it), + provenance | Critical safety record shared across care & prescribing |
| `Observation` | `id`, `patient_id`, `code`, `label`, `value_numeric`, `value_text`, `unit`, `effective_at`, `condition_case_id` (nullable), + provenance | Shared vitals and general labs |
| `Encounter` | `id`, `patient_id`, `organization_id`, `clinician_user_id`, `encounter_type`, `start_at`, `end_at`, `status` | Consultation, hospitalization, discharge, tele-followup |
| `ClinicalNote` | `id`, `encounter_id`, `patient_id`, `author_user_id`, `note_type`, `body`, `signature_status` (`draft`/`signed`/`amended`), `signed_at`, `ai_generation_id` (nullable) | Signed notes are immutable; AI drafts clearly flagged |
| `TimelineEvent` | `id`, `patient_id`, `event_time`, `event_type`, `title`, `summary_snippet`, `source_module`, `source_type`, `source_id`, `condition_case_id`, `data_category`, `verification_status` | Materialized unified timeline projection (`ADR-006`) |

---

## 3. Document Vault & Extraction (`documents`) — Member 2 (Storage) / Member 6 (Pipeline)

| Entity | Key Fields | Notes |
|---|---|---|
| `Document` | `id`, `patient_id`, `document_type`, `title`, `storage_key`, `mime_type`, `byte_size`, `sha256_checksum`, `uploaded_by_user_id`, `uploaded_at`, `document_date`, `status` | Original file never stored in public path |
| `DocumentProcessingJob` | `id`, `document_id`, `parser_version`, `status` (`ProcessingJobStatus`), `attempts`, `started_at`, `finished_at`, `error_code` | DB-backed async work queue (`ADR-006`) |
| `SourceReference` | `id`, `document_id`, `page_number`, `section_label`, `text_span`, `bounding_box` (optional JSON) | Grounds extracted facts and RAG citations |
| `ExtractedFact` | `id`, `document_id`, `job_id`, `source_reference_id`, `fact_category`, `field_path`, `extracted_value_json`, `confidence`, `review_status` (`VerificationStatus`) | Always starts as `ai_extracted` |
| `FactReview` | `id`, `fact_id`, `reviewer_user_id`, `reviewer_role`, `decision`, `corrected_value_json`, `comment`, `reviewed_at` | Preserves original extraction vs human edit |

---

## 4. Medications & Prescriptions (`medication`) — Member 2

| Entity | Key Fields | Notes |
|---|---|---|
| `MedicationStatement` | `id`, `patient_id`, `drug_name`, `drug_code`, `dose_text`, `route`, `frequency`, `status` (`active`/`stopped`/`completed`), `prescription_line_id` (nullable), + provenance | Longitudinal medication truth |
| `MedicationCaseLink` | `id`, `medication_id`, `condition_case_id`, `indication_note` | Links one med to multiple condition cases without duplication |
| `Prescription` | `id`, `patient_id`, `prescriber_user_id`, `organization_id`, `encounter_id`, `verification_code_hash`, `issued_at`, `valid_until`, `status` (`PrescriptionStatus`), `signature_ref` | Clinician-authored & signed only |
| `PrescriptionLine` | `id`, `prescription_id`, `drug_name`, `dose_text`, `route`, `frequency`, `prescribed_quantity`, `dispensed_quantity_total`, `duration_text`, `instructions` | Individual prescribed medication |
| `DispenseEvent` | `id`, `prescription_line_id`, `pharmacy_org_id`, `pharmacist_user_id`, `dispensed_quantity`, `dispense_type` (`partial`/`full`), `dispensed_at`, `notes` | Pharmacist-recorded dispensing |
| `MedicationReviewFlag` | `id`, `patient_id`, `prescription_ids[]`, `flag_type`, `explanation`, `status` (`open`/`acknowledged`/`dismissed`), `reviewed_by_user_id`, `source_type` | Non-diagnostic review flag (human reviewed) |

---

## 5. Caregivers & Care Coordination (`caregivers`, `coordination`) — Members 2 & 4

| Entity | Key Fields | Notes |
|---|---|---|
| `CaregiverInvitation` | `id`, `patient_id`, `invited_contact`, `token_hash`, `requested_actions[]`, `requested_categories[]`, `valid_until`, `status` | Owned by `caregivers` (Member 2); creates `PatientAccessGrant` on acceptance |
| `CarePlan` | `id`, `patient_id`, `author_user_id`, `organization_id`, `condition_case_id` (nullable), `goal_summary`, `status`, `start_date`, `review_date` | Owned by `coordination` (Member 4) |
| `CareTask` | `id`, `patient_id`, `care_plan_id`, `task_type`, `title`, `description`, `due_at`, `assigned_to_user_id`, `status` (`CareTaskStatus`), `source_id` | Supports `status_unknown` for unconfirmed gaps |
| `Appointment` | `id`, `patient_id`, `organization_id`, `clinician_user_id`, `condition_case_id`, `start_at`, `channel` (`in_person`/`telehealth`), `location`, `status` | Scheduled visit |
| `Referral` | `id`, `patient_id`, `referring_clinician_id`, `target_specialty`, `destination_org_id`, `reason`, `status`, `created_at` | Tracks referral lifecycle |
| `TestOrderReference` | `id`, `patient_id`, `requested_by_user_id`, `test_name`, `requested_at`, `status`, `result_document_id` (nullable) | Coordination pointer to external lab test |
| `Notification` | `id`, `recipient_user_id`, `channel`, `template_key`, `payload_json`, `scheduled_at`, `delivery_status` | Reminder history |

---

## 6. Condition Registry (`condition_registry` — M1), Cancer (`cancer` — M5) & Diabetes (`diabetes` — M7)

| Entity | Key Fields | Notes |
|---|---|---|
| `ConditionCase` | `id`, `patient_id`, `module_type` (`cancer`/`diabetes`), `status` (`ConditionCaseStatus`), `lead_clinician_id`, `lead_org_id`, `opened_at`, `closed_at` | Registry linking `patient_id` to active modules |
| `CancerCase` | `condition_case_id` (PK), `patient_id`, `diagnosis_label`, `diagnosis_date`, `stage_summary`, `oncology_team_summary`, `verification_status` | Clinician-authored oncology profile |
| `TreatmentPlan` | `id`, `condition_case_id`, `patient_id`, `regimen_name`, `protocol_ref`, `planned_cycles`, `start_date`, `status`, `approved_by_clinician_id` | No automated chemo protocol selection |
| `ChemoCycle` | `id`, `treatment_plan_id`, `cycle_number`, `planned_start_date`, `status` | Organizes sessions |
| `TreatmentSession` | `id`, `cycle_id`, `condition_case_id`, `patient_id`, `facility_org_id`, `scheduled_at`, `actual_at`, `status`, `clinician_note_ref` | Planned & completed sessions |
| `CancerSymptomReport` | `id`, `condition_case_id`, `patient_id`, `symptom_name`, `severity_grade` (1–5), `onset_at`, `patient_note`, `verification_status` | Self-reported oncology side effect |
| `OncologyFollowUp` | `id`, `condition_case_id`, `patient_id`, `due_date`, `requested_tests`, `pending_result`, `owner_user_id`, `care_task_id` (nullable) | Links oncology schedule with coordination |
| `DiabetesCase` | `condition_case_id` (PK), `patient_id`, `diabetes_type` (`type_1`/`type_2`/`gestational`/`other`), `diagnosis_date`, `target_fasting_min`, `target_fasting_max` | Clinician-defined target ranges only |
| `DiabetesMonitoringPlan` | `id`, `condition_case_id`, `frequency_instructions`, `defined_by_clinician_id`, `updated_at` | Clinician monitoring instructions |
| `GlucoseReading` | `id`, `condition_case_id`, `patient_id`, `value_mg_dl`, `unit` (`mg/dL`/`mmol/L`), `measured_at`, `context` (`fasting`/`pre_meal`/`post_meal`/`bedtime`/`random`), `source_device`, `verification_status` | Normalized internally; charted with trends |
| `HbA1cRecord` | `id`, `condition_case_id`, `patient_id`, `value_percent`, `test_date`, `source_document_id` (nullable), `observation_id` (nullable), `verification_status` | Links lab source document |
| `DiabetesFollowUp` | `id`, `condition_case_id`, `patient_id`, `due_date`, `outstanding_test`, `assigned_clinician_id`, `care_task_id` (nullable) | Diabetes review schedule |

---

## 7. AI Infrastructure (`ai_assistant`) — Member 6

| Entity | Key Fields | Notes |
|---|---|---|
| `DocumentChunk` | `id`, `document_id`, `patient_id`, `page_number`, `chunk_index`, `content_text`, `embedding` (`vector`), `data_category` | Indexed only for active, readable documents |
| `AIGeneration` | `id`, `patient_id`, `actor_user_id`, `capability_name`, `model_name`, `prompt_version`, `input_refs_json`, `output_json`, `citations_json`, `ai_status` (`AIOutputStatus`), `reviewed_by_user_id`, `reviewed_at`, `created_at` | Full traceability for every LLM call |
| `PromptVersion` | `id`, `capability_name`, `version_tag`, `template_hash`, `is_active`, `created_at` | Prompt governance & reproducibility |
