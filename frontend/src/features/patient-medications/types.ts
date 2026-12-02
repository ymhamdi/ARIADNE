/**
 * Patient Medications DTO mirrors (Member 3).
 *
 * PROVISIONAL: Member 2's `medication` module has no schemas or router yet (its AGENT_GUIDE says
 * "Not Started"). Field names come from docs/contracts/data-dictionary.md §4 and the endpoint list
 * in api-contracts.md; `PrescriptionStatus` is the shared canonical enum from shared-schemas.md.
 * Anything not in those documents is marked below. Re-check against the real DTOs when they land.
 */
import type { WithProvenance } from "@/features/patient-dashboard";

export type MedicationStatus = "active" | "stopped" | "completed";

export interface MedicationStatementDTO extends WithProvenance {
  id: string;
  patient_id: string;
  drug_name: string;
  drug_code: string | null;
  dose_text: string | null;
  route: string | null;
  frequency: string | null;
  status: MedicationStatus;
  /** Set when the medicine came from a prescription line. */
  prescription_line_id: string | null;
  /**
   * From `MedicationCaseLink`. api-contracts.md mentions "optional `condition_case_ids`"; the exact
   * response field is PROVISIONAL. Without the condition registry (D3) the UI cannot name the
   * condition, so it only says the medicine is linked to a follow-up.
   */
  condition_case_ids?: string[];
}

/**
 * Body of `POST /patients/{patient_id}/medications` when the patient adds a medicine themselves.
 * PROVISIONAL. The server records it as `self_reported` / `patient_input`; the client never sends
 * a verification status.
 */
export interface MedicationStatementCreate {
  drug_name: string;
  dose_text?: string;
  route?: string;
  frequency?: string;
}

export type PrescriptionStatus =
  | "draft"
  | "signed"
  | "partially_dispensed"
  | "dispensed"
  | "cancelled"
  | "expired";

export interface PrescriptionLineDTO {
  id: string;
  prescription_id: string;
  drug_name: string;
  dose_text: string | null;
  route: string | null;
  frequency: string | null;
  prescribed_quantity: number;
  dispensed_quantity_total: number;
  duration_text: string | null;
  instructions: string | null;
}

export interface PrescriptionDTO {
  id: string;
  patient_id: string;
  prescriber_user_id: string;
  organization_id: string | null;
  encounter_id: string | null;
  issued_at: string;
  valid_until: string | null;
  status: PrescriptionStatus;
  /** PROVISIONAL: nesting lines inside the prescription is assumed. */
  lines: PrescriptionLineDTO[];
  /**
   * OPEN QUESTION (D8): the dispensing workflow says the patient sees the verification code in
   * `/patient/medications`, but the server stores only its hash and returns the plain code to the
   * prescribing doctor. Shown only if the patient DTO ever includes it; never generated here.
   */
  verification_code?: string | null;
}
