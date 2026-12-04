/**
 * Doctor workspace types.
 *
 * - BFF read models mirror `backend/app/modules/workspaces/schemas.py` (Member 4).
 * - Encounter and note shapes match Member 2's `patient_core` schemas (branch
 *   `PatientCoreBackend`, 2026-12-02); prescription shapes match their `medication` schemas
 *   (branch `feat/m2-medication-backend`, b39f9d4).
 */
import type { DataCategory, VerificationStatus } from "@/lib/types/contracts";
import type { AppointmentDTO, CareTaskDTO } from "@/features/care-coordination";

export type BriefSection =
  | "profile"
  | "allergies"
  | "active_medications"
  | "recent_timeline"
  | "condition_cases"
  | "care_tasks"
  | "upcoming_appointments";

export interface PatientProfileRef {
  patient_id: string;
  display_name: string;
  date_of_birth: string | null;
  sex: string | null;
  city: string | null;
}

export interface AllergyRef {
  substance: string;
  reaction: string | null;
  severity: string | null;
  verification_status: VerificationStatus;
}

export interface MedicationRef {
  medication_id: string;
  name: string;
  dose_text: string | null;
  verification_status: VerificationStatus;
}

export interface TimelineItemRef {
  occurred_at: string;
  category: DataCategory;
  title: string;
  verification_status: VerificationStatus;
}

export interface ConditionCaseRef {
  id: string;
  patient_id: string;
  module_type: "cancer" | "diabetes";
  status: "active" | "remission" | "inactive" | "closed";
  lead_clinician_id: string | null;
}

export interface ProvisionalPatientCreate {
  first_name: string;
  last_name: string;
  date_of_birth?: string | null;
  preferred_language?: string;
  blood_type?: string | null;
  initial_clinician_user_id: string;
}

export interface ProvisionalPatientCreatedDTO {
  patient: {
    id: string;
    profile_status: "provisional" | "active";
  };
  profile: {
    patient_id: string;
    first_name: string;
    last_name: string;
    date_of_birth: string | null;
    preferred_language: string | null;
    blood_type: string | null;
  };
  claim_code: string | null;
}

export interface ClinicianShareQrDTO {
  qr_token: string;
  share_path: string;
  expires_at: string;
  clinician_user_id: string;
  clinician_name: string;
  organization_id: string;
  organization_name: string;
  suggested_categories: DataCategory[];
}

export interface ClinicianShareQrResolveDTO {
  clinician_user_id: string;
  clinician_name: string;
  organization_id: string;
  organization_name: string;
  suggested_categories: DataCategory[];
  expires_at: string;
}

export interface DoctorRosterItemDTO {
  patient_id: string;
  display_name: string | null;
  date_of_birth: string | null;
  relationship_role: string;
  linked_since: string;
  open_task_count: number | null;
  tasks_needing_confirmation: number | null;
  next_appointment_at: string | null;
}

export interface DoctorRosterDTO {
  organization_id: string;
  items: DoctorRosterItemDTO[];
  mock_sections: string[];
  generated_at: string;
}

export interface DoctorPatientBriefDTO {
  patient_id: string;
  allowed_categories: DataCategory[];
  profile: PatientProfileRef | null;
  allergies: AllergyRef[] | null;
  active_medications: MedicationRef[] | null;
  recent_timeline: TimelineItemRef[] | null;
  active_condition_cases: ConditionCaseRef[];
  open_care_tasks: CareTaskDTO[] | null;
  tasks_needing_confirmation: CareTaskDTO[] | null;
  upcoming_appointments: AppointmentDTO[] | null;
  withheld_sections: BriefSection[];
  mock_sections: BriefSection[];
  generated_at: string;
}

// --- Member 2 write contracts (encounters, notes, prescriptions) -----------------------------

export type EncounterType =
  | "consultation"
  | "hospitalization"
  | "discharge"
  | "telehealth"
  | "emergency"
  | "follow_up";
export type NoteType = "consultation" | "progress" | "discharge" | "addendum";
export type SignatureStatus = "draft" | "signed" | "amended";

export interface EncounterCreate {
  encounter_type: EncounterType;
  start_at?: string | null;
  end_at?: string | null;
  status?: "planned" | "in_progress" | "completed" | "cancelled";
  reason?: string | null;
}

export interface EncounterDTO {
  id: string;
  patient_id: string;
  organization_id: string | null;
  clinician_user_id: string;
  encounter_type: EncounterType;
  start_at: string;
  end_at: string | null;
  status: string;
  reason: string | null;
}

export interface ClinicalNoteCreate {
  note_type: NoteType;
  body: string;
  signature_status: Extract<SignatureStatus, "draft" | "signed">;
}

export interface ClinicalNoteDTO {
  id: string;
  encounter_id: string;
  patient_id: string;
  author_user_id: string;
  author_role: string;
  organization_id: string | null;
  note_type: NoteType;
  body: string;
  signature_status: SignatureStatus;
  signed_at: string | null;
  parent_note_id: string | null;
  ai_generation_id: string | null;
}

export type Route = "oral" | "topical" | "inhaled" | "subcutaneous" | "intramuscular" | "intravenous" | "other";

export interface PrescriptionLineCreate {
  drug_name: string;
  dose_text: string;
  route: Route;
  frequency: string;
  prescribed_quantity: number;
  duration_text?: string | null;
  instructions?: string | null;
}

export interface PrescriptionCreate {
  encounter_id?: string | null;
  valid_until: string;
  /** Printed for the pharmacist. The live adapter fills both from the signed-in session. */
  prescriber_name?: string | null;
  organization_name?: string | null;
  lines: PrescriptionLineCreate[];
}

export interface PrescriptionLineDTO {
  id: string;
  prescription_id: string;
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

export interface PrescriptionDTO {
  id: string;
  patient_id: string;
  prescriber_user_id: string;
  prescriber_name: string | null;
  organization_id: string | null;
  organization_name: string | null;
  encounter_id: string | null;
  issued_at: string;
  valid_until: string | null;
  status: "draft" | "signed" | "partially_dispensed" | "dispensed" | "cancelled" | "expired";
  signature_ref: string | null;
  lines: PrescriptionLineDTO[];
  created_at: string;
  updated_at: string;
}

export interface PrescriptionCreatedDTO {
  prescription: PrescriptionDTO;
  /** Plain code returned ONCE at issuance (only its hash is stored). Case-sensitive. */
  verification_code: string;
}
