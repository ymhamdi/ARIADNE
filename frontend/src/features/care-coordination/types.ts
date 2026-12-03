/**
 * Care Coordination DTOs — mirror `backend/app/modules/coordination/schemas.py` (Member 4).
 */
import type { ActorRole } from "@/lib/types/contracts";

export type CareTaskStatus =
  | "pending"
  | "in_progress"
  | "completed"
  | "status_unknown"
  | "cancelled";

export type CareTaskType =
  | "follow_up_visit"
  | "lab_test"
  | "imaging"
  | "medication_review"
  | "referral_follow_up"
  | "patient_education"
  | "other";

export type TaskSourceModule = "manual" | "cancer" | "diabetes" | "document_fact";
export type CarePlanStatus = "active" | "on_hold" | "completed" | "cancelled";
export type AppointmentChannel = "in_person" | "telehealth";
export type AppointmentStatus = "scheduled" | "confirmed" | "completed" | "cancelled";
export type ReferralStatus = "requested" | "accepted" | "completed" | "declined" | "cancelled";

interface Authored {
  created_by_user_id: string;
  created_by_role: ActorRole;
  organization_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface CarePlanDTO extends Authored {
  id: string;
  patient_id: string;
  condition_case_id: string | null;
  title: string;
  goal_summary: string;
  status: CarePlanStatus;
  start_date: string;
  review_date: string | null;
}

export interface CarePlanCreate {
  title: string;
  goal_summary: string;
  condition_case_id?: string | null;
  start_date?: string | null;
  review_date?: string | null;
}

export interface CareTaskDTO extends Authored {
  id: string;
  patient_id: string;
  care_plan_id: string | null;
  condition_case_id: string | null;
  task_type: CareTaskType;
  title: string;
  description: string | null;
  due_at: string | null;
  assigned_to_user_id: string | null;
  status: CareTaskStatus;
  status_note: string | null;
  status_changed_at: string | null;
  status_changed_by_user_id: string | null;
  completed_at: string | null;
  source_module: TaskSourceModule;
  source_id: string | null;
}

export interface CareTaskCreate {
  title: string;
  task_type: CareTaskType;
  description?: string | null;
  due_at?: string | null;
  assigned_to_user_id?: string | null;
  care_plan_id?: string | null;
  condition_case_id?: string | null;
}

export interface CareTaskUpdate {
  status?: CareTaskStatus;
  status_note?: string | null;
  due_at?: string | null;
}

export interface AppointmentDTO extends Authored {
  id: string;
  patient_id: string;
  clinician_user_id: string | null;
  condition_case_id: string | null;
  start_at: string;
  duration_minutes: number;
  channel: AppointmentChannel;
  location: string | null;
  reason: string | null;
  status: AppointmentStatus;
}

export interface AppointmentCreate {
  start_at: string;
  duration_minutes?: number;
  channel: AppointmentChannel;
  location?: string | null;
  reason?: string | null;
  clinician_user_id?: string | null;
  condition_case_id?: string | null;
}

export interface ReferralDTO extends Authored {
  id: string;
  patient_id: string;
  referring_clinician_id: string;
  target_specialty: string;
  destination_org_id: string | null;
  condition_case_id: string | null;
  reason: string;
  status: ReferralStatus;
  follow_up_task_id: string | null;
}

export interface ReferralCreate {
  target_specialty: string;
  reason: string;
  destination_org_id?: string | null;
  condition_case_id?: string | null;
  follow_up_due_at?: string | null;
}

/** Who is looking at the board. Only changes which buttons are offered; the server decides. */
export type CoordinationViewer = "clinician" | "patient" | "caregiver";
