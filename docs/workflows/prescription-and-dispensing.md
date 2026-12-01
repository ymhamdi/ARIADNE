# Workflow 4: Prescription Issuance & Pharmacy Dispensing

Covers **Test Workflow 5** and **Scenario C**: Doctor issues signed prescription -> Patient presents verification code -> Pharmacist verifies and records partial/full dispensing under strict least privilege.

---

## 1. Participants & Modules
- **Actors**: Doctor (`clinician`), Patient (`patient`), Pharmacist (`pharmacist`)
- **Modules**: `medication` (M2), `workspaces` (M4), `patient_core` (M2), `security` & `audit` (M1), `pharmacy-workspace` (M4), `patient-medications` (M3)

---

## 2. End-to-End Sequence

```mermaid
sequenceDiagram
    participant D as Doctor (M4 UI)
    participant MED as Medication Module (M2)
    participant P as Patient (M3 UI)
    participant PH as Pharmacist (M4 UI)
    participant PC as Patient Core Timeline (M2)

    D->>MED: POST /api/v1/patients/{id}/prescriptions (lines, encounter_id)
    MED->>MED: Generate verification_code, hash with SHA-256, lock Prescription(status="signed")
    MED->>PC: Emit PrescriptionIssued -> Append TimelineEvent
    MED-->>D: PrescriptionDTO + plain verification_code (shown to patient)

    P->>P: Views prescription & verification code in /patient/medications
    P->>PH: Presents prescription_id + verification_code at pharmacy

    PH->>MED: POST /api/v1/pharmacy/prescriptions/verify (prescription_id, verification_code)
    MED-->>PH: PharmacyPrescriptionDTO ONLY (prescribed lines & remaining qty; NO oncology/diabetes notes)

    PH->>MED: POST /api/v1/prescriptions/{rx_id}/dispense-events (line_id, qty=30 of 90)
    MED->>MED: Update dispensed_quantity_total=30, status="partially_dispensed", reconcile MedicationStatement
    MED->>PC: Emit MedicationDispensed -> Append TimelineEvent
    MED-->>PH: 201 DispenseEventDTO (remaining_quantity=60)
```

---

## 3. Least-Privilege & Integrity Rules
- Pharmacist attempting `GET /api/v1/patients/{id}/summary`, `/timeline`, or `/documents` receives `403 ACCESS_DENIED_SCOPE`.
- Dispensing more than `prescribed_quantity - dispensed_quantity_total` returns `400 VALIDATION_ERROR`.
- Non-diagnostic discrepancies (e.g., duplicate therapy suspected) create a `MedicationReviewFlag` for prescriber/pharmacist human review—never an automated block.
