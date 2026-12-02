/**
 * Doctor workspace types.
 *
 * - BFF read models mirror `backend/app/modules/workspaces/schemas.py` (Member 4).
 * - Encounter / note / prescription write shapes follow docs/contracts/data-dictionary.md §2 and
 *   §4. Member 2 owns those endpoints; adjust here if their final DTOs differ.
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

export type EncounterType = "consultation" | "tele_followup" | "hospitalization" | "discharge";
export type NoteType = "consultation" | "progress" | "discharge_summary" | "addendum";
export type SignatureStatus = "draft" | "signed" | "amended";

export interface EncounterCreate {
  encounter_type: EncounterType;
  start_at: string;
}

export interface EncounterDTO {
  id: string;
  patient_id: string;
  organization_id: string | null;
  clinician_user_id: string;
  encounter_type: EncounterType;
  start_at: string;
  status: string;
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
  note_type: NoteType;
  body: string;
  signature_status: SignatureStatus;
  signed_at: string | null;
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
  lines: PrescriptionLineCreate[];
}

export interface PrescriptionLineDTO extends PrescriptionLineCreate {
  id: string;
  dispensed_quantity_total: number;
}

export interface PrescriptionIssuedDTO {
  id: string;
  patient_id: string;
  status: "signed";
  issued_at: string;
  valid_until: string;
  lines: PrescriptionLineDTO[];
  /** Plain code returned ONCE at issuance (only its hash is stored). */
  verification_code: string;
}
