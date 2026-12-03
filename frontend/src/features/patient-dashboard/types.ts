/**
 * Patient Core DTOs consumed by the patient dashboard (Member 3).
 *
 * Mirrors Member 2's `backend/app/modules/patient_core/schemas.py` field for field
 * (branch `PatientCoreBackend`, not yet merged into `dev`). Shared types are not yet
 * available in `@/lib/types` (owned by Member 1), so they live here until a Contract
 * Change Proposal moves them. Pydantic `datetime` / `date` fields arrive as ISO strings.
 */
import type { DataCategory, ProvenanceMetadata } from "@/lib/types/contracts";

export type PatientProfileStatus = "provisional" | "active";

export interface PatientDTO {
  id: string;
  user_id: string | null;
  profile_status: PatientProfileStatus;
  created_by_org_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface PatientProfileDTO {
  patient_id: string;
  first_name: string;
  last_name: string;
  /** ISO date (`YYYY-MM-DD`). */
  date_of_birth: string | null;
  sex_at_birth: string | null;
  blood_type: string | null;
  preferred_language: string | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
  created_at: string;
  updated_at: string;
}

export interface PatientIdentifierDTO {
  id: string;
  patient_id: string;
  system: string;
  value: string;
  issuer_org_id: string | null;
  created_at: string;
}

/** The backend DTO types `severity` as `str`; creation accepts only these values. */
export type AllergySeverity = "mild" | "moderate" | "severe" | "unknown";

export interface AllergyDTO {
  id: string;
  patient_id: string;
  substance: string;
  reaction: string | null;
  severity: string;
  provenance: ProvenanceMetadata;
}

export interface ClinicalConditionDTO {
  id: string;
  patient_id: string;
  label: string;
  icd_or_code: string | null;
  /** `active` | `resolved` | `inactive` on creation; typed `str` in the DTO. */
  clinical_status: string;
  /** ISO date (`YYYY-MM-DD`). */
  onset_date: string | null;
  linked_condition_case_id: string | null;
  provenance: ProvenanceMetadata;
}

export interface ObservationDTO {
  id: string;
  patient_id: string;
  code: string;
  label: string;
  value_numeric: number | null;
  value_text: string | null;
  unit: string | null;
  effective_at: string;
  condition_case_id: string | null;
  provenance: ProvenanceMetadata;
}

export interface EncounterDTO {
  id: string;
  patient_id: string;
  organization_id: string | null;
  clinician_user_id: string;
  encounter_type: string;
  start_at: string;
  end_at: string | null;
  status: string;
  reason: string | null;
  created_at: string;
  updated_at: string;
}

/** `GET /api/v1/patients/{patient_id}/summary` — permission-filtered by the server. */
export interface PatientSummaryDTO {
  patient: PatientDTO;
  profile: PatientProfileDTO | null;
  identifiers: PatientIdentifierDTO[];
  allergies: AllergyDTO[];
  conditions: ClinicalConditionDTO[];
  recent_observations: ObservationDTO[];
  recent_encounters: EncounterDTO[];
  allowed_categories: DataCategory[];
}

/** Anything that carries shared provenance metadata. */
export interface WithProvenance {
  provenance: ProvenanceMetadata;
}
