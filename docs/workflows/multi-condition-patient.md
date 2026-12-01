# Workflow 5: Multi-Condition Patient (Cancer + Diabetes)

Covers **Test Workflow 6** and **Scenario A**: Synthetic patient *Sarah Benali* managing both active **Cancer** and **Diabetes** cases without duplicate core records or privacy leakage.

---

## 1. Participants & Modules
- **Actors**: Patient, Oncologist (`clinician`), Endocrinologist/GP (`clinician`), Caregiver (optional)
- **Modules**: `patient_core` (M2), `medication` (M2), `condition_registry` (M1), `cancer` (M5), `diabetes` (M7), `ai` (M6), `patient-workspace` (M3), `doctor-workspace` (M4)

---

## 2. Architecture in Action

```mermaid
flowchart TB
    PAT["One Patient ID: Sarah Benali<br/>(patient_core.patients)"]
    PAT --> CORE["Shared Core:<br/>Allergies, Discharge PDFs, Encounters"]
    PAT --> MEDS["Shared MedicationStatement:<br/>Dexamethasone linked via MedicationCaseLink to Cancer<br/>Metformin linked to Diabetes"]
    PAT --> CREG["Condition Registry (M1)"]
    CREG --> CC["Cancer Case (M5)<br/>Chemo Cycles, Sessions, Fatigue Symptom"]
    CREG --> DC["Diabetes Case (M7)<br/>Glucose Readings, HbA1c, Monitoring Plan"]
    CORE & MEDS & CC & DC --> TL["Unified Timeline (patient_core.timeline_events)<br/>Filterable: All | Cancer | Diabetes | Core"]
```

---

## 3. Step-by-Step Flow

1. Clinician activates two condition cases under the same `patient_id`: `POST /api/v1/patients/{id}/condition-cases` (`cancer` and `diabetes`) -> emits `ConditionCaseActivated`.
2. Sarah logs a morning fasting glucose reading (`POST .../diabetes/glucose-readings`) AND reports chemotherapy-related fatigue (`POST .../cancer/symptoms`). Both emit `ConditionMeasurementRecorded` tagged with their respective `condition_case_id` and `data_category`.
3. `patient_core.timeline_events` renders both events chronologically in `/patient/timeline`, where Sarah can view *All* or filter by *Cancer* / *Diabetes*.
4. Shared medications (e.g., corticosteroids affecting blood glucose during chemo) are stored **once** in `medication.medication_statements` and linked to relevant condition cases via `MedicationCaseLink`.
5. Sarah requests a combined consultation preparation summary (`POST /api/v1/ai/patients/{id}/consultation-prep`). Member 6's orchestrator loads permitted Core + Cancer + Diabetes DTOs and returns a cited `AI Draft` brief.
6. If an external specialist only holds a `PatientAccessGrant` scoped to `["profile", "allergies", "medications", "diabetes"]`, `PolicyEngine` excludes `cancer` records from their brief, timeline, and AI queries automatically.
