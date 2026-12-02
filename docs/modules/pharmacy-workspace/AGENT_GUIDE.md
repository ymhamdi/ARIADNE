# AGENT_GUIDE — Pharmacy Workspace (`pharmacy-workspace`)

> **Primary Owner:** Member 4 (Professional Workspaces)  
> **Assignment:** [member-04-professional-workspaces.md](../../team/assignments/member-04-professional-workspaces.md)  
> **Code Path:** `backend/app/modules/workspaces/` (pharmacy routes), `frontend/src/app/(pharmacy)/`, `frontend/src/features/pharmacy-workspace/`

---

## 1. Module Purpose
Deliver a focused, least-privilege workspace enabling pharmacists to verify prescription authenticity, view minimum required prescription details, record partial or full dispensing, and flag non-diagnostic review alerts without exposing the patient's broader medical history.

## 2. Problems It Solves
- Closes the medication continuity gap between prescriber, patient, and dispensing pharmacy.
- Enforces strict privacy: pharmacists do not gain general chart access simply by dispensing a drug.
- Tracks partial vs full dispensing accurately across refills/visits.

## 3. Features and Submodules
- Prescription lookup & verification (`prescription_id` + `verification_code` / QR token).
- Line-item dispensing form (partial quantity vs full remaining quantity, pharmacist note).
- Non-diagnostic `MedicationReviewFlag` creation (e.g., potential duplicate or dosage clarification needed for prescriber review).
- Pharmacy organization dispense history log.

## 4. What It Owns
- Pharmacy BFF endpoint (`GET /api/v1/workspaces/pharmacy/dispense-history`) in `backend/app/modules/workspaces/`.
- `frontend/src/app/(pharmacy)/` and `frontend/src/features/pharmacy-workspace/`.
- Frontend tests under `frontend/tests/professional/`.

## 5. What It Does NOT Own
- Authoritative `Prescription`, `PrescriptionLine`, `DispenseEvent`, and `MedicationStatement` tables/logic (`medication/` — Member 2).
- Patient Core timeline, documents, or Cancer/Diabetes condition records (forbidden to display or fetch here).

## 6. Data Models and Relationships
Consumes strictly scoped DTOs from Member 2's `MedicationService`: `PharmacyPrescriptionDTO`, `DispenseEventCreateDTO`, `DispenseEventDTO`, `MedicationReviewFlagDTO`.

## 7. API Endpoints and Contracts
- `POST /api/v1/pharmacy/prescriptions/verify` (implemented by Member 2 `medication`, consumed by Pharmacy UI).
- `POST /api/v1/prescriptions/{prescription_id}/dispense-events` (implemented by Member 2 `medication`).
- `GET /api/v1/workspaces/pharmacy/dispense-history` (implemented by Member 4 `workspaces`, scoped to active `pharmacy` organization).

## 8. Dependencies on Other Modules
- **Member 1**: `pharmacist` role & pharmacy `X-Organization-Id` context + `AuditService`.
- **Member 2**: `MedicationServiceProtocol` (verify, dispense, flag).

## 9. Events Produced or Consumed
Actions trigger `MedicationDispensed` inside Member 2's `medication` module.

## 10. Expected Workflows and Sequence Diagrams
See [prescription-and-dispensing.md](../../workflows/prescription-and-dispensing.md).

## 11. AI Integration Points
- None directly inside Pharmacy Workspace MVP. Any duplicate/conflict alert shown is a deterministic `MedicationReviewFlag` requiring professional review, never an automated block on care.

## 12. Security and Permissions
- Requires `X-Active-Role: pharmacist` + active `Organization(type="pharmacy")`.
- Verification requires valid `verification_code` matching `Prescription.verification_code_hash`; invalid codes log a failed `AuditEvent` and return `403`/`404`.
- UI and BFF MUST NEVER request `patient_core`, `cancer`, `diabetes`, or `documents` endpoints.

## 13. Testing Requirements
- Backend tests: invalid verification code rejected, over-dispensing > remaining quantity rejected (`400`), pharmacist accessing `/patients/{id}/timeline` returns `403`.
- Frontend tests: partial dispense updates remaining quantity, full dispense marks line `dispensed`.

## 14. Acceptance Criteria
- Pharmacist verifies a prescription via code, records partial and then remaining dispensing, and creates an audit trail while seeing zero non-prescription patient records.

## 15. Current Implementation Status
| Component | Status | Notes |
|---|---|---|
| `GET /workspaces/pharmacy/dispense-history` | Implemented, tested (branch `feat/m4-youssef-workspaces-bff`) | Pharmacist role **and** an active organization of type `pharmacy` (a pharmacist membership in a clinic is refused). Rows come only from the active pharmacy; each row carries prescription-line data + patient initials, never a `patient_id`. Audited. Paginated. |
| Medication dependency | **MOCK_ADAPTER** | `MedicationPort.list_dispense_events_for_pharmacy` until Member 2 merges `MedicationService`; response carries `is_mock: true`. |
| Pharmacy Portal UI (`/pharmacy/dashboard`) | Implemented, tested against MOCK_ADAPTER (branch `feat/m4-youssef-pharmacy-workspace`) | Verify by number + code (one generic error for wrong code / unknown number); prescription lines + initials + substance-level allergy alert only; per-line partial or "dispense all remaining" with client-side over-dispense guard and an idempotency key per submit; expired / closed prescriptions cannot be dispensed; non-blocking review request to the prescriber; own pharmacy's dispense log. `vitest` 8 tests in `tests/professional/PharmacyWorkspace.test.tsx`, including a check that the live adapter never reaches `/patients/*`, documents, timeline or condition endpoints. `next build` OK. Not yet run against a live backend. |

Request / response shapes the UI expects from Member 2 (please confirm or tell Member 4 what differs — `features/pharmacy-workspace/types.ts`):
- `POST /pharmacy/prescriptions/verify` `{prescription_id, verification_code}` → `PharmacyPrescriptionDTO` with `lines[].line_id` and optional `allergy_alert: string[] | null`.
- `POST /prescriptions/{id}/dispense-events` `{line_id, dispensed_quantity, notes?, idempotency_key}` → `{id, line_id, dispensed_quantity, dispense_type, remaining_quantity, prescription_status, dispensed_at}`; `400 VALIDATION_ERROR` when over the remaining quantity, `409 DUPLICATE_RESOURCE` on a replayed `idempotency_key`.
- **Proposed new endpoint:** `POST /prescriptions/{id}/review-flags` `{flag_type, explanation}` → `MedicationReviewFlag` (`status: "open"`). It is not in the API contract yet.

Proposal for Member 2: expose `list_dispense_events_for_pharmacy(pharmacy_org_id, *, limit, offset) -> (list[DispenseRecordRef], total)` on `MedicationServiceProtocol`, returning the minimal row shape in `workspaces/ports.py::DispenseRecordRef`.
