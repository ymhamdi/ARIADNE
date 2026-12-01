# WaselCare — Full System & Data Architecture

> **Project direction:** a multi-actor healthcare coordination platform built around one longitudinal patient record, reusable condition-specific modules, and controlled information exchange between patients and authorized healthcare actors.
>
> **Architecture principle:** one patient, one shared care context, many authorized participants — without giving every participant access to everything.

---

## 1. The big picture

WaselCare combines two dimensions that should remain separate in the design:

1. **Patient-data architecture:** a common patient foundation plus optional condition-specific modules (for example, Cancer and Diabetes).
2. **Actor/workspace architecture:** different interfaces and permissions for patients, doctors, pharmacists, caregivers and, optionally, insurers.

The patient profile is the shared anchor. Condition modules add specialist information; actor workspaces provide the actions each participant is allowed to perform.

```mermaid
flowchart TB
    subgraph ACTORS[People and organizations]
      P[Patient]
      D[Doctor / care team]
      PH[Pharmacist]
      CG[Authorized caregiver]
      IN[Insurer - optional]
      LAB[Lab / hospital - future integration]
    end

    subgraph CHANNELS[Role-specific workspaces]
      PW[Patient app]
      DW[Doctor workspace]
      PHW[Pharmacy workspace]
      CGW[Caregiver view]
      IW[Claims workspace]
    end

    subgraph PLATFORM[WaselCare platform]
      IAM[Identity, organizations, roles & consent]
      CORE[Patient Core - shared medical context]
      COND[Condition Module Framework]
      COORD[Care Coordination]
      RX[Medication & Prescription Coordination]
      DOC[Document Intelligence]
      AI[AI Context & Assistance]
      AUDIT[Audit, provenance & governance]
    end

    P --> PW
    D --> DW
    PH --> PHW
    CG --> CGW
    IN --> IW
    LAB -. future .-> PLATFORM

    PW --> IAM
    DW --> IAM
    PHW --> IAM
    CGW --> IAM
    IW --> IAM

    IAM --> CORE
    IAM --> COORD
    CORE <--> COND
    CORE <--> COORD
    CORE <--> RX
    DOC --> CORE
    CORE --> AI
    COND --> AI
    COORD --> AI
    RX --> AI
    IAM --> AUDIT
    CORE --> AUDIT
    COND --> AUDIT
    COORD --> AUDIT
    RX --> AUDIT
```

### What each layer means

| Layer | Responsibility | Example |
|---|---|---|
| Actor workspaces | Give each actor only the workflows and information relevant to their role | A pharmacist sees a prescription and its validation status, not the patient's full oncology notes |
| Identity & permissions | Authenticate users and enforce organization membership, care relationships, consent and purpose | A doctor can access a patient while assigned to the care team |
| Patient Core | Store shared, reusable medical and care information | Allergies, documents, encounters, general medication list, appointments |
| Condition modules | Store additional information for a particular condition or specialty | Cancer treatment cycles; diabetes glucose readings |
| Coordination services | Connect the steps in a patient's care journey | Referral, appointment, test and discharge follow-up |
| AI services | Extract, organize, retrieve and summarize information with source traceability | Extract dates from a discharge summary and show the source page |
| Governance | Record who did what, why, and which source supports a fact | Audit trail and document provenance |

---

## 2. Actors and what each one can do

A person can have more than one role. For example, a doctor may also be a patient. Roles are assigned in the context of an organization and a patient relationship; being a platform user does not automatically grant access to every patient.

```mermaid
flowchart LR
  PAT[Patient] -->|uploads, confirms, shares| W[WaselCare]
  DOC[Doctor] -->|records clinical notes, plans, referrals| W
  PH[Pharmacist] -->|checks prescription, records dispensing| W
  CG[Caregiver] -->|helps with permitted tasks| W
  INS[Insurer] -->|reviews limited claim evidence| W
  W -->|approved summaries, reminders, status updates| PAT
  W -->|relevant patient context| DOC
  W -->|prescription-specific information| PH
  W -->|authorized care tasks| CG
  W -->|minimum claim information| INS
```

| Actor | Main workspace | Typical actions | What they should not automatically see |
|---|---|---|---|
| Patient | Patient app | View own timeline; upload documents; confirm extracted facts; manage sharing; report symptoms; track tasks | Another patient's information |
| Doctor / clinician | Clinical workspace | View assigned patient context; add signed notes; create care plans, referrals and prescriptions; review patient reports | Unrelated records or records outside the care relationship and permitted purpose |
| Pharmacist | Pharmacy workspace | Verify an authentic prescription; record partial/full dispensing; flag a prescription issue for professional review | Full patient history, unrelated diagnoses, private consultation notes |
| Caregiver | Limited caregiver view | Help with appointments, reminders and agreed tasks; view specifically shared summaries | Full record unless explicitly and appropriately authorized |
| Insurer | Claims workspace (optional) | Review claim status and minimum required supporting documents | Full medical timeline, unrelated conditions, private notes |
| Hospital / laboratory | Integration endpoint (future) | Send verified encounter or test-result data through agreed interfaces | General platform access merely because it is a provider |

### Important distinction: access is not the same as ownership

WaselCare should not assume that one central app replaces the official records held by hospitals or clinicians. It is a coordination layer and patient-facing longitudinal view. A record should retain its author, organization, timestamp, verification status and source. Legal responsibilities and data-controller roles must be checked against the applicable Tunisian framework before deployment.

---

## 3. Patient-data architecture: Core + condition modules

The most important modeling decision is to **avoid creating a separate patient record for every disease**. Each patient has one core identity and shared care context. They may have zero, one or many condition cases linked to that core.

```mermaid
flowchart TB
  PAT[Patient ID] --> CORE[Patient Core]
  CORE --> DEM[Profile & demographics]
  CORE --> HIST[Shared clinical context]
  CORE --> DOCS[Documents & source records]
  CORE --> MED[Medication history]
  CORE --> CARE[Care team, encounters & timeline]
  CORE --> TASKS[Appointments, referrals & follow-ups]

  PAT --> REG[Condition Registry]
  REG --> CANCER[Cancer Case Module]
  REG --> DIAB[Diabetes Case Module]
  REG --> OTHER[Future condition modules]

  CANCER --> C1[Treatment plan & cycles]
  CANCER --> C2[Sessions & oncology follow-up]
  CANCER --> C3[Patient-reported side effects]
  DIAB --> D1[Glucose readings]
  DIAB --> D2[HbA1c & other results]
  DIAB --> D3[Diabetes monitoring plan]

  CORE --> UNIFIED[Unified care timeline]
  CANCER --> UNIFIED
  DIAB --> UNIFIED
```

### 3.1 Patient Core — available to every patient

The Core contains concepts that are useful regardless of diagnosis:

- **Patient profile:** stable patient identifier and basic profile information.
- **Shared clinical context:** allergies, general medical history, conditions, observations and encounter summaries.
- **Documents:** discharge summaries, laboratory reports, imaging reports, prescriptions and referral letters.
- **Medication context:** current medication statements and medication history, with source and status.
- **Care network:** assigned clinicians, organizations and explicitly authorized caregivers.
- **Care journey:** encounters, appointments, referrals, care plans, tasks and follow-up status.
- **Consent and audit:** access grants, sharing decisions and access history.

The Core should support structured facts and attached documents together. A PDF remains the original source; extracted facts are linked back to the original file and page or section.

### 3.2 Condition Registry — which modules are active?

The Condition Registry links a patient to one or more condition cases. It answers: *Which condition-specific workflows and data structures apply to this patient?*

Example:

```json
{
  "patient_id": "pat_001",
  "active_condition_cases": [
    {"case_id": "case_cancer_01", "module": "cancer", "status": "active"},
    {"case_id": "case_diabetes_01", "module": "diabetes", "status": "active"}
  ]
}
```

This is illustrative data, not a clinical standard. A condition case should have its own status, responsible care team, dates and links to shared records.

### 3.3 Cancer module — illustrative scope

```mermaid
flowchart TB
  CC[Cancer Case] --> ONC[Oncology profile]
  CC --> TP[Treatment plan]
  TP --> CYC[Cycles / planned sessions]
  CYC --> SES[Actual treatment sessions]
  CC --> SYM[Patient-reported symptoms & side effects]
  CC --> ONCFU[Oncology follow-up tasks]
  CC --> DOC[Linked oncology documents]
  SES --> TL[Shared patient timeline]
  SYM --> TL
  ONCFU --> TL
```

| Submodule | Example data | Main users |
|---|---|---|
| Oncology profile | Cancer case reference, diagnosis details as entered by clinician, diagnosis date, responsible oncology team | Patient (appropriate summary), oncologist |
| Treatment plan | Clinician-authored regimen/protocol reference, planned start/end, status, responsible clinician | Oncology team; patient sees approved plan |
| Treatment sessions | Planned/actual date, facility, session status, clinician-authored notes reference | Oncology team, patient |
| Symptom reporting | Symptom type, severity scale, onset, patient note, report time | Patient, authorized oncology team |
| Oncology follow-up | Next review, tests requested, pending result, assigned owner | Patient, oncology team |

WaselCare records and coordinates the plan; it does **not** choose chemotherapy, calculate doses, decide treatment changes or independently triage symptoms. Any escalation rule must be configured and approved by the clinical team.

### 3.4 Diabetes module — illustrative scope

```mermaid
flowchart TB
  DC[Diabetes Case] --> DP[Diabetes profile]
  DC --> MON[Monitoring plan]
  MON --> GLU[Glucose readings]
  DC --> LAB[HbA1c / linked lab results]
  DC --> MED[Linked medication statements]
  DC --> SYM[Patient-reported symptoms]
  DC --> DFU[Diabetes follow-up tasks]
  GLU --> TL[Shared patient timeline]
  LAB --> TL
  SYM --> TL
  DFU --> TL
```

| Submodule | Example data | Main users |
|---|---|---|
| Diabetes profile | Diabetes type, date recorded, responsible clinician | Patient, clinician |
| Monitoring plan | Clinician-defined measurement schedule and instructions | Patient, clinician |
| Glucose readings | Value, unit, timestamp, context (e.g. fasting or post-meal), source/device | Patient, clinician |
| Lab results | HbA1c value, unit, test date, laboratory/source document | Patient, clinician |
| Diabetes follow-up | Review date, outstanding test, assigned clinician | Patient, clinician |

The application can chart patient-entered measurements and show trends. It must not independently change insulin or medication doses. Thresholds and clinical responses require clinician-defined rules and review.

### 3.5 How multiple conditions coexist

For a patient with both cancer and diabetes:

- Shared allergies, documents, encounters, medication history and care team remain in the Core.
- The Cancer Case stores oncology-specific treatment and symptom information.
- The Diabetes Case stores diabetes-specific monitoring information.
- A single unified timeline displays relevant events from all three places.
- Shared medications are not duplicated just because they relate to more than one condition. A medication can be linked to one or more indications/cases.
- A clinician with permission can see the relevant combined context; a pharmacist may see prescription-specific data only.

---

## 4. Application modules and their submodules

This section describes the logical modules. In the first implementation, they can live in one backend application while remaining separated by folders, services, database schemas or clearly defined domain boundaries.

### 4.1 Identity, organizations and access control

**Purpose:** establish who is using WaselCare, in what role, and under which organization or patient relationship.

```mermaid
flowchart LR
  AUTH[Authentication] --> USER[User & profile]
  USER --> ROLE[Role / organization membership]
  ROLE --> REL[Patient-care relationship]
  REL --> POLICY[Permission policy]
  POLICY --> CONSENT[Consent / access grant]
  POLICY --> AUDIT[Audit event]
```

Submodules:

- Authentication and account recovery.
- User profile and organization membership.
- Role assignment (patient, clinician, pharmacist, caregiver, insurer reviewer, administrator).
- Patient-care relationship (assigned clinician, treating organization, caregiver link).
- Consent and scoped access grants.
- Session/security controls and audit logging.

Key data models:

| Entity | Important fields | Notes |
|---|---|---|
| `User` | `user_id`, `email_or_phone`, `display_name`, `account_status` | Login identity; avoid storing unnecessary profile details here |
| `Organization` | `organization_id`, `name`, `type`, `status` | Clinic, hospital, pharmacy, insurer, laboratory |
| `OrganizationMembership` | `user_id`, `organization_id`, `role`, `status` | Role is scoped to an organization |
| `PatientAccessGrant` | `patient_id`, `grantee_id`, `scope`, `purpose`, `valid_from`, `valid_until`, `status` | Explicit, limited access |
| `CareTeamMembership` | `patient_id`, `clinician_id`, `organization_id`, `relationship`, `start_at`, `end_at` | Helps determine legitimate care access |
| `ConsentRecord` | `patient_id`, `grantee`, `data_categories`, `purpose`, `decision`, `created_at`, `expires_at` | Store consent history; do not silently overwrite previous decisions |
| `AuditEvent` | `actor_id`, `patient_id`, `action`, `resource_type`, `resource_id`, `purpose`, `timestamp`, `outcome` | Append-only access and change record |

### 4.2 Patient Core & longitudinal record

**Purpose:** provide the stable shared context used by all condition modules and care workflows.

Submodules:

- Patient profile and identifiers.
- Clinical conditions and medical history.
- Allergies and reactions.
- Observations and measurements (generic structure).
- Encounters and clinical notes.
- Documents and extracted facts.
- General medication statements.
- Unified patient timeline.

Key data models:

| Entity | Important fields | Relationships |
|---|---|---|
| `Patient` | `patient_id`, `profile_status`, `created_at` | Root record for patient context |
| `PatientIdentifier` | `patient_id`, `system`, `value`, `issuer` | Optional identifier from an external organization; protect carefully |
| `ClinicalCondition` | `condition_id`, `patient_id`, `code_or_label`, `status`, `onset_date`, `recorded_by` | General condition list; links to a specialized case when applicable |
| `Allergy` | `allergy_id`, `patient_id`, `substance`, `reaction`, `severity`, `verification_status`, `source_document_id` | Source and verification are important |
| `Observation` | `observation_id`, `patient_id`, `code`, `value`, `unit`, `effective_at`, `source`, `status` | Generic measurement/result; specialist modules may add context |
| `Encounter` | `encounter_id`, `patient_id`, `organization_id`, `clinician_id`, `type`, `start_at`, `end_at`, `status` | Consultation, admission, discharge or remote follow-up |
| `ClinicalNote` | `note_id`, `encounter_id`, `author_id`, `body_or_reference`, `signature_status`, `created_at` | Authored by a clinician; AI drafts are not signed notes |
| `MedicationStatement` | `medication_id`, `patient_id`, `drug_concept`, `dose_text`, `route`, `frequency`, `status`, `source` | What the patient is reported/recorded to be taking; not itself a prescription |
| `TimelineEvent` | `event_id`, `patient_id`, `event_type`, `event_time`, `source_type`, `source_id`, `visibility` | Unified view; ideally a projection from authoritative records |

### 4.3 Document Intelligence module

**Purpose:** turn uploaded or imported documents into searchable, traceable information without losing the original source.

```mermaid
flowchart LR
  UP[Upload / import] --> STORE[Private file storage]
  STORE --> PARSE[PDF text extraction / OCR]
  PARSE --> CLASS[Document classification]
  CLASS --> EXTRACT[Structured field extraction]
  EXTRACT --> VALID[Schema & confidence validation]
  VALID --> REVIEW[Patient / clinician review]
  REVIEW --> FACTS[Confirmed structured facts]
  STORE --> PROV[Source provenance]
  FACTS --> CORE[Patient Core / relevant condition case]
  PROV --> CORE
```

Submodules and models:

| Submodule | Data model | Main fields |
|---|---|---|
| File intake | `Document` | `document_id`, `patient_id`, `document_type`, `storage_key`, `uploaded_by`, `uploaded_at`, `mime_type`, `checksum`, `status` |
| Parsing | `DocumentProcessingJob` | `job_id`, `document_id`, `parser_version`, `status`, `started_at`, `finished_at`, `error_code` |
| Extraction | `ExtractedFact` | `fact_id`, `document_id`, `field_path`, `extracted_value`, `confidence`, `page_number`, `text_span`, `review_status` |
| Confirmation | `FactReview` | `fact_id`, `reviewer_id`, `decision`, `corrected_value`, `reviewed_at` |
| Traceability | `SourceReference` | `source_id`, `document_id`, `page_or_section`, `text_span`, `source_type` |

**Rule:** an extracted fact is initially a *candidate*, not automatically a verified clinical fact. Keep statuses such as `extracted`, `patient_confirmed`, `clinician_verified`, `rejected`. Record corrections rather than silently replacing the original extraction.

### 4.4 Care Coordination module

**Purpose:** ensure the next step after a visit, referral, test or discharge is visible, assigned and trackable.

```mermaid
flowchart TB
  CP[Care plan] --> TASK[Care task]
  TASK --> APPT[Appointment]
  TASK --> REF[Referral]
  TASK --> TEST[Test / result follow-up]
  TASK --> REM[Reminder / notification]
  APPT --> STATUS[Status update]
  REF --> STATUS
  TEST --> STATUS
  STATUS --> TL[Unified timeline]
  STATUS --> DASH[Patient & clinician dashboards]
```

Submodules and models:

| Entity | Important fields | Purpose |
|---|---|---|
| `CarePlan` | `care_plan_id`, `patient_id`, `author_id`, `condition_case_id` (nullable), `goal_summary`, `status`, `start_date`, `review_date` | Clinician-authored or clinician-approved plan |
| `CareTask` | `task_id`, `patient_id`, `care_plan_id`, `task_type`, `description`, `due_at`, `assigned_to`, `status`, `source_id` | A follow-up action with an owner and deadline |
| `Appointment` | `appointment_id`, `patient_id`, `organization_id`, `clinician_id`, `start_at`, `location_or_channel`, `status` | Planned consultation or remote visit |
| `Referral` | `referral_id`, `patient_id`, `referring_clinician_id`, `target_specialty`, `destination_org_id`, `reason`, `status`, `created_at` | Tracks referral from issue to completion |
| `TestOrderReference` | `test_ref_id`, `patient_id`, `requested_by`, `test_type`, `requested_at`, `status`, `result_document_id` | Coordination reference; not a laboratory ordering system unless integrated |
| `Notification` | `notification_id`, `recipient_id`, `channel`, `template`, `scheduled_at`, `delivery_status` | Reminder delivery and history |

Care-gap detection can flag a task that appears overdue or a result that has not been linked. It should say **“follow-up status unknown / action may be pending”**, not assume the patient failed to comply. Some care steps may happen outside WaselCare.

### 4.5 Medication & Prescription Coordination module

**Purpose:** keep medication information consistent across the patient, prescriber and pharmacy while leaving clinical decisions to qualified professionals.

```mermaid
sequenceDiagram
  participant D as Doctor
  participant W as WaselCare
  participant P as Patient
  participant PH as Pharmacist
  D->>W: Create and sign prescription
  W->>P: Show prescription and instructions
  P->>PH: Presents prescription / authorized verification
  PH->>W: Verify prescription status
  W-->>PH: Return minimum required details
  PH->>W: Record full or partial dispensing
  W->>P: Update medication history / status
  W->>D: Make dispensing status available to authorized care team
```

Submodules and models:

| Entity | Important fields | Purpose |
|---|---|---|
| `Prescription` | `prescription_id`, `patient_id`, `prescriber_id`, `organization_id`, `issued_at`, `valid_until`, `status`, `signature_reference` | Clinician-issued prescription |
| `PrescriptionLine` | `line_id`, `prescription_id`, `medication_concept`, `dose_text`, `route`, `frequency`, `quantity`, `duration_text`, `instructions` | One prescribed item |
| `DispenseEvent` | `dispense_id`, `prescription_line_id`, `pharmacy_org_id`, `pharmacist_id`, `dispensed_quantity`, `dispensed_at`, `status` | Records what was actually dispensed |
| `MedicationStatement` | As defined in Patient Core | Current/reported medication view, reconciled from prescription and patient/clinician review |
| `MedicationReviewFlag` | `flag_id`, `patient_id`, `prescription_ids`, `flag_type`, `explanation`, `status`, `reviewed_by` | Non-diagnostic review flag, e.g. possible duplicate or conflicting information |

A flag is **not** a finding of fraud or wrongdoing. It must be explainable, reviewed by an authorized professional and allow correction. WaselCare must not generate or alter prescriptions, recommend controlled-medication doses, or automatically block care based only on an AI score.

### 4.6 AI Context & Assistance module

**Purpose:** assist with organization and explanation, while grounding each answer in records the user is allowed to access.

```mermaid
flowchart TB
  subgraph SOURCES[Permitted sources]
    DOC[Documents & extracted facts]
    CORE[Patient Core]
    CASE[Condition cases]
    CARE[Care tasks / encounters]
  end
  SOURCES --> FILTER[Permission and patient-context filter]
  FILTER --> RETR[Retrieve relevant records]
  RETR --> LLM[LLM: summarize / answer / draft]
  LLM --> CHECK[Source, schema and safety checks]
  CHECK --> OUT[Answer with citations / draft / warning]
  OUT --> HUMAN[Patient confirmation or clinician review]
  HUMAN --> SAVE[Save approved output with provenance]
```

Submodules:

- **Document extraction assistant:** classify documents and propose structured facts.
- **Patient Q&A (RAG):** answer questions from permitted records, showing which document/page supports the answer.
- **Plain-language explanation:** rephrase clinician-provided instructions; preserve the source meaning and state when something is unclear.
- **Consultation preparation:** summarize recent events, medications, questions and pending tests for a visit.
- **Handover generation:** create a draft summary for a receiving clinician, approved by the patient and/or responsible clinician as appropriate.
- **Coordination intelligence:** identify apparently missing steps, overdue tasks or inconsistent records for human review.

AI output states should be explicit: `draft`, `needs_review`, `approved`, `rejected`. Every generated summary should retain its input references, model/version, generation time and reviewer. AI is not the author of a diagnosis or prescription.

### 4.7 Caregiver module

**Purpose:** let a patient delegate specific practical tasks without handing over the entire record.

Submodules: invitation and verification; permission selection; task assistance; notification preferences; access review and revocation.

Core model: `CaregiverGrant(patient_id, caregiver_user_id, permitted_actions, visible_data_categories, valid_from, valid_until, status)`. Example permissions: `view_appointments`, `manage_reminders`, `view_discharge_checklist`. Avoid a universal `full_access` default.

### 4.8 Insurance / claims module — optional, deliberately narrow

**Purpose:** support an administrative claim workflow without turning WaselCare into an insurer's medical surveillance system.

Submodules: claim submission reference; document checklist; claim status; limited evidence sharing; decision/status receipt.

Core models: `InsurancePolicyReference`, `Claim`, `ClaimDocumentLink`, `ClaimStatusEvent`, `ClaimAccessGrant`.

An insurer should see only the information and documents needed for the specific claim, under an appropriate legal basis and explicit access controls. This module is a later extension, not an MVP dependency and not the platform's central purpose.

---

## 5. Shared data model and entity relationships

The following ER diagram shows the main relationships. It is intentionally a logical model: implementation can split tables into separate database schemas, but the identifiers and relationships should stay consistent.

```mermaid
erDiagram
  USER ||--o{ ORGANIZATION_MEMBERSHIP : joins
  ORGANIZATION ||--o{ ORGANIZATION_MEMBERSHIP : has
  PATIENT ||--o{ PATIENT_ACCESS_GRANT : grants
  USER ||--o{ PATIENT_ACCESS_GRANT : receives
  PATIENT ||--o{ CARE_TEAM_MEMBERSHIP : has
  USER ||--o{ CARE_TEAM_MEMBERSHIP : serves
  PATIENT ||--o{ CONSENT_RECORD : records
  PATIENT ||--o{ AUDIT_EVENT : concerns

  PATIENT ||--o{ CLINICAL_CONDITION : has
  PATIENT ||--o{ ALLERGY : has
  PATIENT ||--o{ OBSERVATION : has
  PATIENT ||--o{ ENCOUNTER : attends
  ENCOUNTER ||--o{ CLINICAL_NOTE : contains
  PATIENT ||--o{ DOCUMENT : stores
  DOCUMENT ||--o{ EXTRACTED_FACT : yields
  EXTRACTED_FACT ||--o{ FACT_REVIEW : reviewed_by
  PATIENT ||--o{ MEDICATION_STATEMENT : has

  PATIENT ||--o{ CONDITION_CASE : has
  CONDITION_CASE ||--o| CANCER_CASE : specializes
  CONDITION_CASE ||--o| DIABETES_CASE : specializes
  CANCER_CASE ||--o{ TREATMENT_SESSION : includes
  CANCER_CASE ||--o{ SYMPTOM_REPORT : has
  DIABETES_CASE ||--o{ GLUCOSE_READING : has
  CONDITION_CASE ||--o{ CARE_PLAN : may_have

  PATIENT ||--o{ CARE_PLAN : has
  CARE_PLAN ||--o{ CARE_TASK : creates
  PATIENT ||--o{ APPOINTMENT : has
  PATIENT ||--o{ REFERRAL : has
  PATIENT ||--o{ PRESCRIPTION : receives
  PRESCRIPTION ||--o{ PRESCRIPTION_LINE : contains
  PRESCRIPTION_LINE ||--o{ DISPENSE_EVENT : dispensed_as
  PATIENT ||--o{ CLAIM : may_submit
```

### 5.1 Data ownership and source-of-truth rules

| Information | Authoritative source in WaselCare | Can AI create it? |
|---|---|---|
| Patient-entered symptom or measurement | Patient-submitted record, labelled as self-reported | AI may structure it, but it remains self-reported until reviewed |
| Signed clinical note | Authoring clinician | No; AI may prepare a draft only |
| Prescription | Prescriber and valid signing process | No |
| Dispensing event | Pharmacist / pharmacy | No |
| Lab result | Laboratory or verified source document | AI may extract a candidate; it cannot validate the result itself |
| Appointment or follow-up task | Authorized care-team member or confirmed patient action | AI may suggest a task; a responsible person confirms it |
| Patient handover summary | Generated draft plus named approver | AI may draft; approval is required before sharing as a clinical handover |

### 5.2 Common metadata every important record should carry

For traceability, important clinical and coordination records should share fields such as:

- `id` (UUID or equivalent stable identifier)
- `patient_id`
- `created_at`, `updated_at`, and clinically relevant `effective_at`
- `recorded_by` / `author_id` and actor role
- `organization_id` when applicable
- `source_type`, `source_id` and document/page reference when applicable
- `verification_status` (for example, self-reported, extracted, confirmed, clinician-verified)
- `visibility` / access category
- `status` and, where needed, a version number

This prevents an AI-extracted value, a patient-reported value and a clinician-verified value from looking identical.

---

## 6. How modules communicate

### 6.1 Communication pattern

For the first version, use a **modular monolith**: one backend deployment, a shared relational database, and strict module boundaries. Modules call one another through documented service interfaces and publish internal domain events for asynchronous work.

```mermaid
flowchart TB
  UI[Web / mobile workspaces] --> API[API gateway / FastAPI application]
  API --> IAM[Identity & policy module]
  API --> DOM[Domain modules]
  subgraph DOM[Domain modules - bounded areas]
    CORE[Patient Core]
    CASE[Condition modules]
    DOC[Documents]
    CARE[Care coordination]
    RX[Medication]
    CLAIM[Claims - optional]
  end
  DOM --> DB[(PostgreSQL)]
  DOC --> OBJ[(Private object storage)]
  DOC --> Q[Background job queue]
  Q --> OCR[OCR / extraction workers]
  OCR --> DB
  DOM --> EVT[Internal domain events]
  EVT --> NOTIF[Notification worker]
  EVT --> SEARCH[Search / vector index]
  AI[AI orchestration] --> DB
  AI --> SEARCH
  API --> AUD[Audit log]
  DOM --> AUD
```

**Why not microservices immediately?** The project needs strong domain separation, not necessarily independently deployed services. A modular monolith is easier to build and test with a small hackathon team. A module can later be extracted into a service if traffic, ownership or integration requirements justify it.

### 6.2 API interaction rules

- Every request is authenticated.
- Every patient-scoped request is authorized for that patient, data category, purpose and action.
- Modules do not query another module's tables directly in arbitrary ways; use service interfaces or shared read models.
- Write operations produce audit events.
- Long-running tasks (OCR, embedding, report generation, notifications) run asynchronously.
- Domain events are versioned and contain identifiers, not unnecessary medical details.

Example internal events:

| Event | Produced by | Consumed by | Effect |
|---|---|---|---|
| `DocumentUploaded` | Document module | Processing worker | Start parsing and classification |
| `FactsExtracted` | Document worker | Review UI / Patient Core | Show candidate facts for confirmation |
| `FactConfirmed` | Review service | Patient Core / condition module | Save approved structured fact |
| `CareTaskCreated` | Care Coordination | Notification worker / timeline | Schedule reminder and update timeline |
| `PrescriptionIssued` | Medication module | Patient workspace / pharmacy verification | Make prescription available through scoped access |
| `MedicationDispensed` | Pharmacy workspace | Medication module / authorized care team | Update dispensing and medication context |
| `ConditionMeasurementRecorded` | Condition module | Timeline / clinician dashboard | Show trend and update relevant view |
| `ConsentRevoked` | Identity & consent | All access policies / active sessions | Stop future access under that grant |

### 6.3 Example API surface

These are illustrative REST endpoints, not a final API contract.

| Area | Example endpoint | Purpose |
|---|---|---|
| Patient Core | `GET /patients/{patient_id}/summary` | Retrieve permission-filtered patient summary |
| Documents | `POST /patients/{patient_id}/documents` | Upload a document |
| Extraction | `GET /documents/{document_id}/extractions` | Review extracted candidate facts |
| Condition registry | `GET /patients/{patient_id}/condition-cases` | List active condition modules |
| Cancer | `POST /condition-cases/{case_id}/treatment-sessions` | Add a planned/actual session (authorized role only) |
| Diabetes | `POST /condition-cases/{case_id}/glucose-readings` | Record a patient measurement |
| Coordination | `POST /patients/{patient_id}/care-tasks` | Create a follow-up task |
| Medication | `POST /prescriptions/{prescription_id}/dispense-events` | Record a pharmacy dispensing event |
| Consent | `POST /patients/{patient_id}/access-grants` | Create a scoped share grant |
| Audit | `GET /patients/{patient_id}/access-history` | Show permitted access history to the patient |

---

## 7. End-to-end scenarios

### Scenario A — patient with both cancer and diabetes

**Situation:** Sarah has diabetes and is receiving cancer treatment. Her records must coexist without duplication or confusion.

```mermaid
sequenceDiagram
  participant S as Sarah
  participant APP as Patient app
  participant CORE as Patient Core
  participant C as Cancer module
  participant D as Diabetes module
  participant AI as AI / coordination
  participant ONC as Oncology team
  participant DOC as Diabetes clinician

  S->>APP: Records fatigue and glucose reading
  APP->>D: Save self-reported glucose reading
  D->>CORE: Publish timeline event
  S->>APP: Reports a treatment side effect
  APP->>C: Save symptom report
  C->>CORE: Publish timeline event
  CORE->>AI: Provide permitted combined context
  AI-->>APP: Prepare a cited summary for review
  S->>APP: Approves sharing with care team
  APP->>ONC: Share oncology-relevant summary
  APP->>DOC: Share diabetes-relevant summary
  ONC-->>CORE: Adds clinician-reviewed note
  DOC-->>CORE: Adds clinician-reviewed note
```

**Result:** the same patient has one global profile, two condition cases and one chronological care journey. Each professional receives only the relevant information they are authorized to see. AI can prepare a summary, but the clinical interpretation remains with the professionals.

### Scenario B — hospital discharge to home

1. A hospital discharge document is uploaded or imported.
2. Document Intelligence extracts discharge date, clinician-stated instructions, medication changes, tests and follow-up recommendations.
3. Extracted facts are shown with source-page references.
4. The patient or authorized clinician checks the extracted information; uncertain items remain unconfirmed.
5. Care Coordination turns approved follow-up instructions into tasks with owners and due dates.
6. The patient receives reminders and can report whether the step occurred.
7. If a result or visit is missing from the platform, WaselCare marks its status as unknown/pending rather than assuming non-compliance.

### Scenario C — doctor to pharmacist medication workflow

1. A doctor issues and signs a prescription through an authorized workflow.
2. WaselCare stores the prescription and exposes a scoped verification view.
3. A pharmacist verifies the prescription and records what was dispensed, including partial dispensing if relevant.
4. The patient's medication history is updated with a clear source and status.
5. The authorized care team can see the dispensing status when relevant to follow-up.

The pharmacist does not need access to the patient's complete medical record. AI does not issue, renew or alter the prescription.

### Scenario D — caregiver helps a patient

1. The patient invites a caregiver.
2. The patient selects allowed actions: view appointments, manage reminders and view a discharge checklist.
3. The caregiver accepts the invitation and verifies their account.
4. The caregiver sees only the selected information and tasks.
5. The patient can review or revoke access; revocation is logged and enforced on subsequent requests.

### Scenario E — insurer claim (future / optional)

1. The patient starts a claim and selects the relevant consultation or document.
2. WaselCare shares only the claim-specific evidence permitted for that claim.
3. The insurer sees the submitted documents and claim status, not the patient's unrelated conditions or full timeline.
4. Claim status updates return to the patient workspace.

---

## 8. Permission model: least privilege by design

Permissions should be a combination of **role + organization + patient relationship + data scope + purpose + time**. A role alone is never enough.

| Data / action | Patient | Assigned doctor | Pharmacist | Caregiver | Insurer |
|---|---|---|---|---|---|
| View global patient summary | Yes | If authorized and relevant | No by default | Only shared summary | No |
| Upload own document | Yes | May upload on patient's behalf with attribution | No | If explicitly allowed | Claim documents only |
| Create/sign clinical note | No | Authorized clinician | No | No | No |
| Create/sign prescription | No | Authorized prescriber | No | No | No |
| Record dispensing | No | No | Authorized pharmacist | No | No |
| Record self-reported measurement/symptom | Yes | May record with clear attribution | No | Only if delegated | No |
| View condition-specific data | Yes | Relevant assigned care team | Only minimum needed for dispensing | Only if shared | Only if claim-relevant and permitted |
| Manage care tasks | Own tasks | Assigned care team | Dispensing-related status only | Delegated tasks only | Claim status only |
| View access history | Own access history | Own audit-relevant activity | Own audit-relevant activity | Own activity | Own claim activity |

This is a conceptual matrix. Exact rights must be reviewed with clinicians, privacy/legal specialists and the applicable Tunisian requirements. Build access checks on the server; hiding a button in the UI is not security.

### Access decision flow

```mermaid
flowchart TD
  REQ[Request for patient data] --> AUTH{Authenticated?}
  AUTH -->|No| DENY[Reject and log]
  AUTH -->|Yes| ROLE{Role and organization valid?}
  ROLE -->|No| DENY
  ROLE -->|Yes| REL{Valid patient relationship or grant?}
  REL -->|No| DENY
  REL -->|Yes| SCOPE{Requested data/action within scope?}
  SCOPE -->|No| DENY
  SCOPE -->|Yes| PURPOSE{Purpose and consent/legal basis valid?}
  PURPOSE -->|No| DENY
  PURPOSE -->|Yes| ALLOW[Allow minimum required access and audit]
```

---

## 9. Technical architecture proposal

This is a practical starting stack, not a requirement of the project.

```mermaid
flowchart TB
  subgraph CLIENTS[Client applications]
    WEB[Next.js web app]
    PWA[Responsive patient / caregiver PWA]
    PORTAL[Role-based doctor, pharmacy and claims portals]
  end
  subgraph BACKEND[Backend - modular monolith]
    API[FastAPI REST API]
    IAM[Identity & policy]
    DOM[Core / conditions / coordination / medication]
    AI[AI orchestration]
    JOB[Background job handlers]
  end
  subgraph DATA[Data layer]
    PG[(PostgreSQL)]
    VEC[(pgvector or vector index)]
    OBJ[(Private object storage)]
    REDIS[(Redis - queue/cache, optional)]
  end
  WEB --> API
  PWA --> API
  PORTAL --> API
  API --> IAM
  API --> DOM
  API --> AI
  DOM --> PG
  AI --> PG
  AI --> VEC
  API --> OBJ
  API --> JOB
  JOB --> REDIS
  JOB --> OBJ
  JOB --> PG
```

Suggested technologies:

| Concern | Practical choice | Why |
|---|---|---|
| Web workspaces | Next.js + TypeScript | Shared UI with role-specific routes |
| Backend | FastAPI | Python ecosystem for document and AI workflows |
| Main database | PostgreSQL | Relational integrity for patients, grants, prescriptions, events and cases |
| File storage | Private S3-compatible storage or private local storage for demo | Keep original documents outside public web paths |
| Background jobs | Redis queue / worker, or a simpler worker for MVP | OCR, embeddings, notifications and report generation are asynchronous |
| Document parsing | PyMuPDF plus OCR such as PaddleOCR/Tesseract | Extract text from digital and scanned PDFs |
| AI extraction | LLM with schema-constrained JSON output + validation | Structure facts, then send them for review |
| Search / RAG | PostgreSQL full-text search + pgvector | Retrieve relevant, permission-filtered text passages |
| Deployment | Docker Compose for demo | Reproducible local deployment |

### Suggested backend organization

```text
backend/
  app/
    api/                    # HTTP routes and request/response schemas
    security/               # authentication, policy checks, consent
    modules/
      patient_core/         # patient, conditions, allergies, encounters, observations
      organizations/        # clinics, pharmacies, insurer orgs, memberships
      condition_registry/   # active condition cases and module routing
      cancer/               # cancer case, treatment plan, sessions, symptoms
      diabetes/             # diabetes case, glucose, HbA1c, monitoring plans
      documents/            # upload, parsing, extraction, provenance, review
      coordination/         # care plans, tasks, appointments, referrals
      medication/           # medication statements, prescriptions, dispensing
      caregivers/           # invitations and delegated permissions
      claims/               # optional narrow insurance workflow
      ai_assistant/         # RAG, summaries, explanation, draft generation
      audit/                # access and change events
    events/                 # internal event contracts and handlers
    workers/                # OCR, embeddings, notifications
    shared/                 # common IDs, timestamps, enums, error types
```

Keep domain logic inside its module. For example, the Diabetes module owns glucose-reading validation and diabetes-specific views; the Core owns patient identity and the general timeline; the coordination module owns care tasks. Do not let every module write directly into every other module's tables.

---

## 10. Data protection, safety and trust requirements

These are architectural requirements, not optional polish:

1. **Synthetic data for the hackathon demo.** Do not use identifiable real patient records unless there is an explicit, lawful and authorized basis with appropriate safeguards.
2. **Private document storage.** No public file URLs; use short-lived signed access or a backend-mediated download after authorization.
3. **Encryption and secrets management.** Encrypt traffic; protect credentials and encryption keys; restrict staff/admin access.
4. **Auditability.** Log access, exports, edits, sharing, consent changes, prescription actions and AI-assisted outputs.
5. **Provenance.** Preserve original files and link every extracted fact or generated summary to its source and review status.
6. **Human review.** Clinicians author/sign clinical decisions. Patients can confirm self-reported data. AI output is visibly a draft until approved.
7. **No autonomous clinical actions.** No diagnosis, triage, prescribing, dose adjustment or treatment modification by AI.
8. **Safe uncertainty.** Missing or contradictory records should be shown as missing/uncertain, not guessed.
9. **Least privilege.** Pharmacists and insurers do not receive the entire patient record by default.
10. **Legal and clinical review.** Confirm data-protection, medical-record, prescription, pharmacy and telemedicine obligations in Tunisia before any real-world deployment.

---

## 11. Recommended implementation order

A full platform is a long-term vision. Build a convincing end-to-end slice first.

| Phase | Build | Demonstrable result |
|---|---|---|
| 1. Foundation | Authentication, patient profile, organization/role model, consent grants, audit events | Patient and doctor accounts with safe patient-scoped access |
| 2. Patient Core | Documents, allergies, medication list, encounters, timeline | One coherent patient history |
| 3. Document Intelligence | Upload, PDF/OCR, extraction, source references, review screen | A discharge document becomes confirmed structured information |
| 4. Coordination | Care plans, tasks, appointment/referral tracking, reminders | Discharge follow-up does not disappear |
| 5. First condition module | Diabetes or cancer case with its core measurements/workflow | Condition-specific records linked to the same patient |
| 6. Second condition module | Add the other module and unified cross-condition timeline | One patient with two active condition cases |
| 7. Doctor workspace | Assigned-patient dashboard, review and handover | Authorized professional collaboration |
| 8. Pharmacy workflow | Prescription verification view and dispense event | Medication continuity across prescriber and pharmacy |
| 9. Caregiver / insurer | Limited caregiver grants; optional claims workflow | Additional actors with restricted permissions |
| 10. Advanced AI | RAG, handover drafts, care-gap and data-inconsistency flags | Traceable assistance with human review |

**Recommended MVP:** Phases 1–5 plus a small doctor handover workflow. Add pharmacy dispensing if the team has enough time. Keep insurance as a future integration. Demonstrate one patient with two conditions only after the Core and one condition module are stable.

---

## 12. One-sentence architecture summary

**WaselCare is a role-based, modular healthcare coordination platform: a shared patient core stores the common medical context, condition-specific modules extend it for diseases such as cancer and diabetes, and permission-controlled workspaces let patients and authorized healthcare actors coordinate the next steps of care.**

> **Scope guardrail:** every feature must improve access, information continuity, care coordination or follow-up. If it does not serve one of those outcomes, it is probably outside the core project.
