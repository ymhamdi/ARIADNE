# ADR-004: Patient Identity Split, Medication Reconciliation & Observations

- **Status**: Accepted
- **Owner**: Member 2 (Patient Core Backend) & Member 1 (Platform Lead)
- **Date**: 2026-12-01

## Context

Phase 0 inspection identified three modeling ambiguities in `WaselCare_Full_System_Architecture.md`:
1. `User` (4.1) vs `Patient` (4.2) omits demographic profile fields (`PatientProfile`) and leaves unclear whether clinics can register a patient record before the patient creates a login account.
2. `MedicationStatement` appears in both Patient Core (4.2) and Medication & Prescription Coordination (4.5), while Section 3.5 states shared medications must link to multiple conditions without duplicating records.
3. Generic `Observation` (Core 4.2) overlaps conceptually with `GlucoseReading` / `HbA1c` (Diabetes 3.4) and `SymptomReport` (Cancer 3.3 & Diabetes 3.4).

## Decision

1. **Identity Split (`User` vs `Patient` + `PatientProfile`)**:
   - `iam.users` holds authentication identity ONLY (`user_id`, `email`, `phone`, `password_hash`, `display_name`, `account_status`).
   - `patient_core.patients` holds medical identity (`patient_id`, nullable unique `user_id`, `profile_status`, `created_at`), paired 1:1 with `patient_core.patient_profiles` (demographics: `first_name`, `last_name`, `date_of_birth`, `sex_at_birth`, `blood_type`, `preferred_language`, `emergency_contact_summary`).
   - Clinics can create an unclaimed `Patient` record (`user_id = NULL`, `profile_status = provisional`) and issue a claim code so the patient can bind their `User` account later.
2. **Medication Reconciliation & Multi-Condition Linking**:
   - `medication` module (Member 2) owns **both** `MedicationStatement` (the reconciled longitudinal list) and `Prescription` / `PrescriptionLine` / `DispenseEvent` / `MedicationReviewFlag`.
   - `medication.medication_case_links(medication_id, condition_case_id, indication_label)` links a single `MedicationStatement` to zero, one, or many active condition cases (e.g., steroids linked to Cancer + influencing Diabetes) without duplicating medication rows.
   - Issuing a prescription or recording a `DispenseEvent` updates/creates a linked `MedicationStatement` with explicit `source_type` (`prescription` or `dispense`) while preserving patient self-reported statements separately by `verification_status`.
3. **Core `Observation` vs Condition Measurements**:
   - `patient_core.observations` stores general cross-specialty vitals and lab results (`blood_pressure`, `weight`, `temperature`, `hba1c`, `cbc`, etc.), optionally tagged with `condition_case_id`.
   - `diabetes` module owns specialized glycemic context (`glucose_readings` with meal/fasting tags, device source, and trend computation) and `hba1c_records` (which reference a source `observation_id` or `document_id`).
   - `cancer` module owns `cancer_symptom_reports` (oncology CTCAE-style severity & regimen cycle association). `diabetes` owns `diabetes_symptom_reports` (hypoglycemia/hyperglycemia symptom context). Both project summary cards to `patient_core.timeline_events`.

## Consequences

- **Positive**: Zero record duplication for multi-condition patients; clean clinic-assisted onboarding; clear provenance across self-reported, dispensed, and clinician-verified meds.
