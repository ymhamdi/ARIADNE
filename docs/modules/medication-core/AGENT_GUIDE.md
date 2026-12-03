# AGENT_GUIDE — Medication Core (`medication-core`)

> **Primary Owner:** Member 2 (Patient Core Backend)  
> **Assignment:** [member-02-patient-core.md](../../team/assignments/member-02-patient-core.md)  
> **Code Path:** `backend/app/modules/medication/` | **DB Schema:** `medication`

---

## 1. Module Purpose
Maintain the single reconciled medication history (`MedicationStatement`), clinician-signed prescriptions (`Prescription`, `PrescriptionLine`), pharmacist dispensing records (`DispenseEvent`), multi-condition medication links (`MedicationCaseLink`), and non-diagnostic medication review flags.

## 2. Problems It Solves
- Prevents duplicate medication entries when a drug relates to multiple conditions (e.g., Cancer and Diabetes — `ADR-004`).
- Distinguishes self-reported medications from clinician-prescribed and pharmacy-dispensed entries.
- Enables least-privilege prescription verification by pharmacists via opaque `verification_code` without exposing the patient's chart.

## 3. Features and Submodules
- `statements`: `MedicationStatement` + `MedicationCaseLink(medication_id, condition_case_id)`.
- `prescriptions`: Clinician-signed `Prescription` + `PrescriptionLine` + salted SHA-256 `verification_code_hash`.
- `dispensing`: `verify_prescription_for_pharmacy` & `DispenseEvent` (partial/full quantity validation & reconciliation).
- `review_flags`: Non-diagnostic `MedicationReviewFlag` (e.g., potential duplicate entry) for human clinician/pharmacist review.

## 4. What It Owns
- PostgreSQL schema `medication` and all 6 tables.
- `MedicationServiceProtocol` (`interfaces.py`).
- REST endpoints for `/patients/{id}/medications`, `/patients/{id}/prescriptions`, `/pharmacy/prescriptions/verify`, `/prescriptions/{id}/dispense-events`.

## 5. What It Does NOT Own
- Doctor prescribing UI or Pharmacy dispensing UI (Member 4).
- Patient medication UI (Member 3).
- Clinical decisioning, drug interaction prescribing blocks, or automated dose adjustments.

## 6. Data Models and Relationships
- `MedicationStatement(id, patient_id, drug_name, drug_code, dose_text, route, frequency, status, prescription_line_id, + ProvenanceMetadata)` 1:N `MedicationCaseLink(medication_id, condition_case_id, indication_note)`.
- `Prescription(id, patient_id, prescriber_user_id, organization_id, encounter_id, verification_code_hash, issued_at, valid_until, status, signature_ref)` 1:N `PrescriptionLine(..., prescribed_quantity, dispensed_quantity_total)` 1:N `DispenseEvent(pharmacy_org_id, pharmacist_user_id, dispensed_quantity, dispense_type, dispensed_at)`.

## 7. API Endpoints and Contracts
- `GET/POST /api/v1/patients/{patient_id}/medications`
- `GET/POST /api/v1/patients/{patient_id}/prescriptions`
- `POST /api/v1/pharmacy/prescriptions/verify`
- `POST /api/v1/prescriptions/{prescription_id}/dispense-events`

## 8. Dependencies on Other Modules
- **Member 1**: `PolicyEngine`, `AuditService`, `EventBus`.
- **Member 2 (`patient_core`)**: `PatientCoreService` (validate `patient_id` & emit timeline events).

## 9. Events Produced or Consumed
- **Produces**: `PrescriptionIssued`, `MedicationDispensed`.
- **Consumes**: `FactConfirmed` (when `fact_category="medication"` promotes confirmed extracted medication into `MedicationStatement`).

## 10. Expected Workflows and Sequence Diagrams
See [prescription-and-dispensing.md](../../workflows/prescription-and-dispensing.md).

## 11. AI Integration Points
- Exposes active `MedicationStatement` DTOs (when authorized) to Member 6 for consultation prep and non-diagnostic duplicate/inconsistency review flags.
- AI NEVER creates, modifies, or signs a `Prescription`.

## 12. Security and Permissions
- Only authenticated `clinician` role may issue/sign a `Prescription`.
- Only authenticated `pharmacist` role with valid `(prescription_id, verification_code)` may verify and record `DispenseEvent`; verification returns `PharmacyPrescriptionDTO` strictly without unrelated conditions or notes.

## 13. Testing Requirements
- Unit tests: partial dispense (`30/90`) -> `partially_dispensed`, remaining (`60/90`) -> `dispensed`, over-dispense (`91/90`) -> `400 VALIDATION_ERROR`.
- RBAC tests: patient blocked from issuing prescription (`403`); pharmacist blocked from viewing patient `MedicationStatement` history without Rx code (`403`).

## 14. Acceptance Criteria
- Prescriptions flow seamlessly from Doctor issue -> Patient visibility -> Pharmacist partial/full dispensing -> Care team continuity without leaking broader chart data.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| Schemas & Architecture | Defined (Phase 1) | Contract defined in `docs/contracts/` |
| Medication & Rx Models/APIs | Pending Merge on `dev` | `backend/app/modules/medication/` currently contains module skeleton (`__init__.py`) on `dev`; implementation resides on feature branch `feat/m2-medication-backend` awaiting integration |
