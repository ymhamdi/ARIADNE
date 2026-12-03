# Module Boundaries & Dependency Rules

WaselCare enforces **strict module encapsulation** inside a modular monolith. No developer or AI agent may violate these boundaries.

---

## 1. Golden Boundary Laws

1. **Private Persistence**: Each module owns its own PostgreSQL schema and SQLAlchemy models. **Zero direct cross-module table reads, writes, joins, or ORM imports.**
2. **Contracted Synchronous Calls**: Cross-module reads or commands MUST go through the target module's published `interfaces.py` Python Protocol / Service Facade (returning Pydantic DTOs, never ORM entities).
3. **Eventual Consistency via Domain Events**: Cross-module side effects (e.g., timeline projection updates, OCR job triggers, RAG re-indexing, notifications) MUST use typed internal events on `app/events/`.
4. **Authorization Before Domain Logic**: Every API endpoint resolves `ActorContext` and checks `PolicyEngine.authorize(...)` before accessing domain data.
5. **Pluggable Condition & AI Slots**: Neither `patient_core` nor `workspaces` hardcodes disease-specific branching (`if cancer... elif diabetes...`) inside core tables. Condition modules register with `condition_registry` and integrate via shared contracts.

---

## 2. Allowed Dependency Graph (DAG)

Dependencies flow **downward/inward** cleanly—cyclic dependencies between domain modules are forbidden.

```text
Layer 0 (Foundation — Member 1):
  app/shared, app/core, app/events

Layer 1 (Cross-Cutting Platform — Member 1):
  app/security (IAM, RBAC, Consent), app/modules/organizations, app/modules/audit, app/modules/condition_registry
  (Depends on: Layer 0)

Layer 2 (Patient Longitudinal Core — Member 2):
  app/modules/patient_core, app/modules/documents, app/modules/medication, app/modules/caregivers
  (Depends on: Layer 0, Layer 1; internal interfaces between patient_core <-> documents/medication)

Layer 3 (Coordination & Condition Extensions — Members 4, 5 & 7):
  app/modules/coordination (Member 4)
  app/modules/cancer (Member 5 — depends on condition_registry)
  app/modules/diabetes (Member 7 — depends on condition_registry)
  (Depends on: Layer 0, Layer 1, Layer 2 interfaces only; emits events back to patient_core timeline)

Layer 4 (Workspace Facades & AI Orchestration — Members 4 & 6):
  app/modules/workspaces (Member 4: Doctor/Clinic/Pharmacy BFF endpoints)
  app/ai/* & app/workers/* (Member 6: Orchestrator, Document Intelligence, RAG, Model Gateway)
  (Depends on: Layer 0–3 service interfaces ONLY; NEVER raw DB access)
```

---

## 3. Explicit Module Boundary Matrix

| Module | Owner | Owns (Authoritative For) | Does NOT Own (Must Delegate/Consume) |
|---|---|---|---|
| **Platform & IAM** (`security`, `organizations`, `audit`, `shared`, `events`) | Member 1 | `User`, auth tokens, `Organization`, `OrganizationMembership`, `CareTeamMembership`, `PatientAccessGrant`, `ConsentRecord`, `AuditEvent`, shared DTOs/enums, event bus | Clinical demographics, medical records, documents, care tasks, condition data, AI prompts |
| **Patient Core** (`patient_core`) | Member 2 | `Patient`, `PatientProfile`, `PatientIdentifier`, `ClinicalCondition`, `Allergy`, `Observation`, `Encounter`, `ClinicalNote`, `TimelineEvent` projection | Auth credentials, raw document bytes, prescriptions/dispensing, disease-specific chemo/glucose tables |
| **Document Vault** (`documents`) | Member 2 | File upload/download auth, private object storage, `Document`, `DocumentProcessingJob` state, `ExtractedFact` persistence, `FactReview`, `SourceReference` | PDF/OCR parsing algorithms, LLM extraction prompts, vector chunk embeddings |
| **Medication Core** (`medication`) | Member 2 | `MedicationStatement`, `MedicationCaseLink`, `Prescription`, `PrescriptionLine`, `DispenseEvent`, `MedicationReviewFlag`, pharmacy verification tokens | Doctor consultation UI, pharmacy UI, clinical decisioning/dose calculation |
| **Caregivers** (`caregivers`) | Member 2 (API) / Member 3 (UI) | `CaregiverInvitation`, invitation verification workflow, caregiver-filtered task/summary DTOs | Core grant/consent enforcement (delegated to `security.PatientAccessGrant`) |
| **Care Coordination** (`coordination`) | Member 4 | `CarePlan`, `CareTask`, `Appointment`, `Referral`, `TestOrderReference`, `Notification`, rule-based overdue/unknown flags | Patient allergies/medications, oncology cycles, diabetes glucose logs |
| **Professional Workspaces** (`workspaces`) | Member 4 | Doctor patient-brief BFF, handover coordination endpoints, Clinic onboarding BFF, Pharmacy workspace UI + verification/dispense UX | Direct writes to `patient_core` or `medication` tables (calls Member 2 service interfaces) |
| **Condition Registry** (`condition_registry`) | Member 1 | `ConditionCase` directory mapping `patient_id -> active modules (cancer, diabetes)` | General `ClinicalCondition` history in Patient Core (links by `condition_id` reference only) |
| **Cancer** (`cancer`) | Member 5 | `CancerCase`, `TreatmentPlan`, `ChemoCycle`, `TreatmentSession`, `CancerSymptomReport`, `OncologyFollowUp` | General allergies/meds/documents; chemotherapy dosing calculations; diabetes tables |
| **Diabetes** (`diabetes`) | Member 7 | `DiabetesCase`, `DiabetesMonitoringPlan`, `GlucoseReading`, `HbA1cRecord`, `DiabetesSymptomReport`, `DiabetesFollowUp`, trend stats | Insulin dose adjustments; raw prescription dispensing; cancer tables |
| **AI & Document Intelligence** (`ai/*`, `workers/*`) | Member 6 | Model Gateway, prompt/model registry, code-based orchestrator, OCR/PDF extraction pipeline, RAG (`document_chunks`), summarization/prep/handover drafts, eval suite | Authoritative clinical records, permissions evaluation (must call Member 1 policy), confirmed fact writes (submits via Member 2 interface) |
| **Insurance / Claims** (`claims`) — *Deferred* | Unassigned (Post-MVP) | Future `InsurancePolicyReference`, `Claim`, `ClaimDocumentLink`, `ClaimAccessGrant` | Any blocking dependency in Phases 2–5 |

---

## 4. Automated Boundary Enforcement (Phase 2+)

Member 1 will include an import-linter / pytest boundary test in `backend/tests/architecture/test_module_boundaries.py` verifying that:
- No module imports `*.models` from any other module.
- No module imports `app.ai.*` internals directly except via `app.ai.orchestrator.interfaces`.
- No frontend feature under `src/features/<A>` imports internals from `src/features/<B>` (except documented slot components exported from `index.ts`).
