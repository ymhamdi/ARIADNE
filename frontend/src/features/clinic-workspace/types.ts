/**
 * Clinic workspace types.
 *
 * - Provisional registration follows docs/workflows/patient-registration.md Path B and the
 *   `PatientProfile` fields of docs/contracts/data-dictionary.md (Member 2 owns `POST /patients`).
 * - Care-team assignment mirrors Member 1's `CareTeamAssignmentCreate` / `CareTeamMembershipDTO`.
 */
import type { DataCategory } from "@/lib/types/contracts";

export type SexAtBirth = "female" | "male" | "unknown";
export type PreferredLanguage = "ar" | "fr" | "en";

export interface ProvisionalPatientCreate {
  first_name: string;
  last_name: string;
  date_of_birth: string;
  sex_at_birth: SexAtBirth;
  preferred_language: PreferredLanguage;
  emergency_contact_name?: string | null;
  emergency_contact_phone?: string | null;
  profile_status: "provisional";
}

export interface ProvisionalPatientCreated {
  patient_id: string;
  profile_status: "provisional";
  /** Plain one-time claim code; only its hash is stored (ADR-004). */
  claim_code: string;
}

export interface ClinicianOption {
  user_id: string;
  display_name: string;
}

export interface CareTeamAssignmentCreate {
  clinician_user_id: string;
  organization_id: string;
  relationship_role: string;
  allowed_categories: DataCategory[];
  end_at?: string | null;
}

export interface CareTeamMembershipDTO {
  id: string;
  patient_id: string;
  clinician_user_id: string;
  organization_id: string;
  relationship_role: string;
  allowed_categories: DataCategory[];
  status: string;
  start_at: string;
  end_at: string | null;
}

/** A patient the clinic is working with in this session (no clinic-wide patient list exists). */
export interface ClinicPatientRef {
  patient_id: string;
  label: string;
}
