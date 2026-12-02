/**
 * Pharmacy workspace types.
 *
 * - `PharmacyPrescriptionDTO` follows docs/security/authorization-rbac.md §3 (the ONLY prescription
 *   view a pharmacist ever receives) and the data dictionary (§4). Member 2 owns the endpoints.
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
  line_id: string;
  drug_name: string;
  dose_text: string;
  route: string;
  frequency: string;
  prescribed_quantity: number;
  remaining_quantity: number;
}

export interface PharmacyPrescriptionDTO {
  prescription_id: string;
  issued_at: string;
  valid_until: string;
  status: PrescriptionStatus;
  /** Initials + verification confirmation only, e.g. "S. S." */
  patient_reference: string;
  prescriber_name: string;
  prescriber_org_name: string;
  lines: PharmacyPrescriptionLine[];
  /** Substance-level warning only, never a diagnosis. */
  allergy_alert: string[] | null;
}

export interface VerifyPrescriptionRequest {
  prescription_id: string;
  verification_code: string;
}

export interface DispenseEventCreate {
  line_id: string;
  dispensed_quantity: number;
  notes?: string | null;
  /** Lets the server drop an accidental double submit (409 DUPLICATE_RESOURCE). */
  idempotency_key: string;
}

export interface DispenseEventDTO {
  id: string;
  prescription_id: string;
  line_id: string;
  dispensed_quantity: number;
  dispense_type: "partial" | "full";
  remaining_quantity: number;
  prescription_status: PrescriptionStatus;
  dispensed_at: string;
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
