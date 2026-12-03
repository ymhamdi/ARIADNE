/**
 * Pharmacy workspace types.
 *
 * - Verification and dispensing shapes match Member 2's `medication` schemas field for field
 *   (branch `feat/m2-medication-backend`, b39f9d4). `PharmacyPrescriptionDTO` is the ONLY
 *   prescription view a pharmacist ever receives (docs/security/authorization-rbac.md §3).
 * - `PharmacyDispenseHistoryDTO` mirrors the Member 4 BFF (`workspaces/schemas.py`).
 * There is intentionally no patient id, diagnosis, timeline or document type anywhere here.
 */

export type PrescriptionStatus =
  | "draft"
  | "signed"
  | "partially_dispensed"
  | "dispensed"
  | "cancelled"
  | "expired";

export interface PharmacyPrescriptionLine {
  id: string;
  drug_name: string;
  drug_code: string | null;
  dose_text: string;
  route: string | null;
  frequency: string | null;
  prescribed_quantity: number;
  dispensed_quantity_total: number;
  remaining_quantity: number;
  duration_text: string | null;
  instructions: string | null;
}

export interface PharmacyPrescriptionDTO {
  prescription_id: string;
  status: PrescriptionStatus;
  issued_at: string;
  /** `null` when the prescriber set no end date. */
  valid_until: string | null;
  prescriber_name: string | null;
  organization_name: string | null;
  /** Initials only, e.g. "S. S." */
  patient_initials: string | null;
  /** Substance-level warnings only, never a diagnosis. */
  severe_drug_allergy_warnings: string[];
  lines: PharmacyPrescriptionLine[];
}

export interface VerifyPrescriptionRequest {
  prescription_id: string;
  /** Case-sensitive: the server compares a hash of exactly these characters. */
  verification_code: string;
}

export interface DispenseEventCreate {
  /** The server checks the code again on every dispense. */
  verification_code: string;
  prescription_line_id: string;
  dispensed_quantity: number;
  /** Lets the server refuse an accidental double submit (409 DUPLICATE_RESOURCE). */
  idempotency_key: string;
  notes?: string | null;
}

/** Carries no remaining quantity and no prescription status: see `dispense.ts`. */
export interface DispenseEventDTO {
  id: string;
  prescription_line_id: string;
  pharmacy_org_id: string;
  pharmacist_user_id: string;
  dispensed_quantity: number;
  /** `full` when this event completed the line. */
  dispense_type: "partial" | "full";
  dispensed_at: string;
  idempotency_key: string | null;
  notes: string | null;
}

export type ReviewFlagType =
  | "possible_duplicate_therapy"
  | "dose_clarification_needed"
  | "interaction_check_requested"
  | "other";

export interface ReviewFlagCreate {
  flag_type: ReviewFlagType;
  explanation: string;
}

export interface ReviewFlagDTO {
  id: string;
  prescription_id: string;
  flag_type: ReviewFlagType;
  explanation: string;
  status: "open" | "acknowledged" | "dismissed";
}

export interface PharmacyDispenseRecordDTO {
  dispense_id: string;
  prescription_id: string;
  dispensed_at: string;
  drug_name: string;
  dose_text: string | null;
  quantity_dispensed: number;
  remaining_quantity: number;
  dispense_type: string;
  dispensed_by_user_id: string;
  patient_reference: string;
}

export interface PharmacyDispenseHistoryDTO {
  pharmacy_org_id: string;
  items: PharmacyDispenseRecordDTO[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
  is_mock: boolean;
}
