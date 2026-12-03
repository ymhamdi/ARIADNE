# Shared Schemas, Identifiers & Canonical Enums

All shared Pydantic schemas and enums MUST live in `backend/app/shared/` (owned by Member 1) and mirror TypeScript interfaces in `frontend/src/lib/types/`.

---

## 1. Canonical Identifiers

All primary and foreign identifiers use standard UUID v4/v7 strings (`UUID`).

| Identifier Name | Authoritative Schema.Table | Description |
|---|---|---|
| `user_id` | `iam.users.id` | Login identity |
| `organization_id` | `iam.organizations.id` | Clinic, hospital, pharmacy, lab |
| `grant_id` | `iam.patient_access_grants.id` | Scoped permission grant |
| `audit_event_id` | `audit.audit_events.id` | Append-only audit entry |
| `patient_id` | `patient_core.patients.id` | Longitudinal patient anchor across all modules |
| `encounter_id` | `patient_core.encounters.id` | Visit / admission / teleconsultation |
| `document_id` | `documents.documents.id` | Original uploaded file metadata |
| `fact_id` | `documents.extracted_facts.id` | Candidate or confirmed extracted datum |
| `medication_id` | `medication.medication_statements.id` | Longitudinal medication statement |
| `prescription_id` | `medication.prescriptions.id` | Clinician-signed prescription |
| `condition_case_id` | `condition_registry.condition_cases.id` | Active disease case (`cancer` / `diabetes`) |
| `care_plan_id` | `coordination.care_plans.id` | Shared or condition-linked care plan |
| `care_task_id` | `coordination.care_tasks.id` | Follow-up task |
| `generation_id` | `ai_assistant.ai_generations.id` | Tracked AI draft/response artifact |

---

## 2. Canonical Enums (`backend/app/shared/enums.py`)

```python
class ActorRole(str, Enum):
    PATIENT = "patient"
    CLINICIAN = "clinician"
    PHARMACIST = "pharmacist"
    CAREGIVER = "caregiver"
    CLINIC_STAFF = "clinic_staff"
    ADMIN = "admin"
    INSURER_REVIEWER = "insurer_reviewer"  # Reserved post-MVP

class OrganizationType(str, Enum):
    CLINIC = "clinic"
    HOSPITAL = "hospital"
    PHARMACY = "pharmacy"
    LABORATORY = "laboratory"
    INSURER = "insurer"  # Reserved post-MVP

class VerificationStatus(str, Enum):
    SELF_REPORTED = "self_reported"
    AI_EXTRACTED = "ai_extracted"
    PATIENT_CONFIRMED = "patient_confirmed"
    CLINICIAN_VERIFIED = "clinician_verified"
    REJECTED = "rejected"

class AIOutputStatus(str, Enum):
    DRAFT = "draft"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"

class ProvenanceSourceType(str, Enum):
    PATIENT_INPUT = "patient_input"
    CLINICIAN_ENTRY = "clinician_entry"
    PHARMACIST_ENTRY = "pharmacist_entry"
    DOCUMENT_EXTRACTION = "document_extraction"
    AI_GENERATED = "ai_generated"
    EXTERNAL_IMPORT = "external_import"

class DataCategory(str, Enum):
    PROFILE = "profile"
    ALLERGIES = "allergies"
    GENERAL_CONDITIONS = "general_conditions"
    OBSERVATIONS = "observations"
    DOCUMENTS = "documents"
    MEDICATIONS = "medications"
    PRESCRIPTIONS = "prescriptions"
    ENCOUNTERS = "encounters"
    CARE_TASKS = "care_tasks"
    APPOINTMENTS = "appointments"
    CANCER = "cancer"
    DIABETES = "diabetes"

class GrantType(str, Enum):
    CAREGIVER_DELEGATION = "caregiver_delegation"
    CLINICIAN_SHARE = "clinician_share"
    ORGANIZATION_SHARE = "organization_share"
    CLAIM_EVIDENCE = "claim_evidence"  # Reserved post-MVP

class AccessPurpose(str, Enum):
    SELF_MANAGEMENT = "self_management"
    TREATMENT = "treatment"
    DISPENSING = "dispensing"
    CAREGIVER_SUPPORT = "caregiver_support"
    CARE_COORDINATION = "care_coordination"
    AUDIT_REVIEW = "audit_review"

class ConditionModuleType(str, Enum):
    CANCER = "cancer"
    DIABETES = "diabetes"

class ConditionCaseStatus(str, Enum):
    ACTIVE = "active"
    REMISSION = "remission"
    INACTIVE = "inactive"
    CLOSED = "closed"

class DocumentType(str, Enum):
    DISCHARGE_SUMMARY = "discharge_summary"
    LAB_REPORT = "lab_report"
    IMAGING_REPORT = "imaging_report"
    PRESCRIPTION = "prescription"
    REFERRAL_LETTER = "referral_letter"
    PATHOLOGY_REPORT = "pathology_report"
    OTHER = "other"

class ProcessingJobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_MANUAL_REVIEW = "needs_manual_review"

class PrescriptionStatus(str, Enum):
    DRAFT = "draft"
    SIGNED = "signed"
    PARTIALLY_DISPENSED = "partially_dispensed"
    DISPENSED = "dispensed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"

class CareTaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    STATUS_UNKNOWN = "status_unknown"  # Used when overdue / outside platform
    CANCELLED = "cancelled"
```

---

## 3. Shared Provenance Mixin & Citation DTOs

### `ProvenanceMetadata` (embedded in clinical/document DTOs)

```json
{
  "recorded_by_user_id": "uuid",
  "recorded_by_role": "clinician",
  "organization_id": "uuid-or-null",
  "source_type": "document_extraction",
  "source_id": "uuid-or-null",
  "source_reference": {
    "document_id": "uuid",
    "page_number": 2,
    "section": "Discharge Medications",
    "text_span": "Metformin 850mg twice daily"
  },
  "verification_status": "patient_confirmed",
  "data_category": "medications",
  "created_at": "2026-12-01T10:00:00Z",
  "updated_at": "2026-12-01T10:05:00Z",
  "effective_at": "2026-11-28T09:00:00Z"
}
```

### `ActorContext` (Resolved by Member 1 `security` middleware)

```python
class ActorContext(BaseModel):
    user_id: UUID
    active_role: ActorRole
    organization_id: UUID | None = None
    purpose: AccessPurpose
    request_id: str
```

### Frontend Pluggable Condition Slot Props Contract

Used by Member 3 (`(patient)`) and Member 4 (`(doctor)`) via Member 1's `features/conditions/` slot container to render Member 5's (`cancer`) and Member 7's (`diabetes`) condition panels without tight coupling:

```typescript
export interface ConditionSlotProps {
  patientId: string;
  caseId: string;
  moduleType: "cancer" | "diabetes";
  viewerMode: "patient" | "clinician" | "caregiver";
  canEdit: boolean;
}
```
