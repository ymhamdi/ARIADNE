/**
 * Cancer feature DTO types — mirror backend/app/modules/cancer/schemas.py.
 * Shared enums (ActorRole, VerificationStatus, PaginatedResponse) come from `@/lib/types/contracts`.
 */
import type { ActorRole, PaginatedResponse, VerificationStatus } from "@/lib/types/contracts";

export type TreatmentPlanStatus = "active" | "on_hold" | "completed" | "discontinued";
export type ChemoCycleStatus = "planned" | "in_progress" | "delayed" | "completed" | "cancelled";
/** No "missed" status by design: unconfirmed sessions are `status_unknown` (safe uncertainty). */
export type TreatmentSessionStatus =
  | "scheduled"
  | "postponed"
  | "completed"
  | "cancelled"
  | "status_unknown";

export interface CancerProfileDTO {
  condition_case_id: string;
  patient_id: string;
  diagnosis_label: string;
  diagnosis_date: string | null;
  stage_summary: string | null;
  oncology_team_summary: string | null;
  verification_status: VerificationStatus;
  recorded_by_user_id: string;
  recorded_by_role: ActorRole;
  created_at: string;
  updated_at: string;
}

export interface ChemoCycleDTO {
  id: string;
  treatment_plan_id: string;
  cycle_number: number;
  planned_start_date: string | null;
  status: ChemoCycleStatus;
}

export interface TreatmentPlanDTO {
  id: string;
  condition_case_id: string;
  patient_id: string;
  regimen_name: string;
  protocol_ref: string | null;
  planned_cycles: number;
  start_date: string | null;
  status: TreatmentPlanStatus;
  approved_by_clinician_id: string;
  organization_id: string | null;
  verification_status: VerificationStatus;
  cycles: ChemoCycleDTO[];
  created_at: string;
  updated_at: string;
}

export interface TreatmentSessionDTO {
  id: string;
  cycle_id: string;
  condition_case_id: string;
  patient_id: string;
  facility_org_id: string | null;
  scheduled_at: string;
  actual_at: string | null;
  status: TreatmentSessionStatus;
  clinician_note_ref: string | null;
  recorded_by_user_id: string;
  verification_status: VerificationStatus;
  created_at: string;
  updated_at: string;
}

export type SeverityGrade = 1 | 2 | 3 | 4 | 5;
export const SEVERITY_GRADES: readonly SeverityGrade[] = [1, 2, 3, 4, 5];

export interface CancerSymptomReportDTO {
  id: string;
  condition_case_id: string;
  patient_id: string;
  symptom_name: string;
  severity_grade: SeverityGrade;
  onset_at: string | null;
  patient_note: string | null;
  verification_status: VerificationStatus;
  recorded_by_user_id: string;
  recorded_by_role: ActorRole;
  created_at: string;
}

/** Body for POST .../symptoms. `verification_status` is deliberately absent (server-derived). */
export interface CancerSymptomReportCreate {
  symptom_name: string;
  severity_grade: SeverityGrade;
  onset_at?: string | null;
  patient_note?: string | null;
}

export interface OncologyFollowUpDTO {
  id: string;
  condition_case_id: string;
  patient_id: string;
  due_date: string;
  requested_tests: string[];
  pending_result: boolean;
  owner_user_id: string;
  care_task_id: string | null;
  created_at: string;
  updated_at: string;
}

/** Everything the panel renders, loaded in one go. `profile` is null until a clinician records it. */
export interface CancerCaseSnapshot {
  profile: CancerProfileDTO | null;
  plans: TreatmentPlanDTO[];
  sessions: TreatmentSessionDTO[];
  symptoms: CancerSymptomReportDTO[];
  followUps: OncologyFollowUpDTO[];
}

export type CancerPage<T> = PaginatedResponse<T>;
