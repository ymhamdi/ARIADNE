/**
 * Clinic workspace types.
 *
 * - Provisional registration matches Member 2's `patient_core` (`PatientCreateRequest` /
 *   `PatientCreateResponseDTO`, branch `PatientCoreBackend`, 2026-12-02). The server makes the
 *   profile provisional because the caller is clinic staff; the client never sends a status.
 * - Care-team assignment mirrors Member 1's `CareTeamAssignmentCreate` / `CareTeamMembershipDTO`.
 */
import type { DataCategory } from "@/lib/types/contracts";

export type SexAtBirth = "female" | "male" | "unknown";
export type PreferredLanguage = "ar" | "fr" | "en";

/** Body of `POST /patients` (Member 2 `PatientCreateRequest`). */
export interface ProvisionalPatientCreate {
  first_name: string;
  last_name: string;
  date_of_birth: string;
  sex_at_birth: SexAtBirth;
  preferred_language: PreferredLanguage;
  emergency_contact_name?: string | null;
  emergency_contact_phone?: string | null;
  /** Adds this clinic clinician as `primary_clinician` on the care team (needs the org header). */
  initial_clinician_user_id?: string | null;
}

/** Raw `PatientCreateResponseDTO` returned by Member 2. */
export interface PatientCreateResponse {
  patient: {
    id: string;
    user_id: string | null;
    profile_status: "provisional" | "active";
    created_by_org_id: string | null;
    created_at: string;
    updated_at: string;
  };
  profile: { first_name: string; last_name: string };
  identifiers: unknown[];
  claim_code: string | null;
}

/** What the clinic screens need from a registration. */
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
