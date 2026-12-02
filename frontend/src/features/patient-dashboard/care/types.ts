/**
 * Care tasks & appointments as the patient sees them (Member 3).
 *
 * Mirrors Member 4's `CareTaskDTO` / `AppointmentDTO` from `backend/app/modules/coordination/
 * schemas.py` on branch `feat/m4-youssef-care-coordination`. That code is NOT on `dev` yet
 * (blocker D6), so these shapes are PROVISIONAL until it merges. `CareTaskStatus` is the shared
 * canonical enum from docs/contracts/shared-schemas.md.
 */
import type { ActorRole } from "@/lib/types/contracts";

export type CareTaskStatus = "pending" | "in_progress" | "completed" | "status_unknown" | "cancelled";

export type CareTaskType =
  | "follow_up_visit"
  | "lab_test"
  | "imaging"
  | "medication_review"
  | "referral_follow_up"
  | "patient_education"
  | "other";

export type TaskSourceModule = "manual" | "cancer" | "diabetes" | "document_fact";

interface AuthoredDTO {
  created_by_user_id: string;
  created_by_role: ActorRole;
  organization_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface CareTaskDTO extends AuthoredDTO {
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

/**
 * PATCH /care-tasks/{task_id}. Member 4's server lets a patient set only `in_progress` or
 * `completed`; `status_unknown` is system-only and `due_at` is clinician-only.
 */
export interface CareTaskPatientUpdate {
  status: "in_progress" | "completed";
  status_note?: string;
}

export type AppointmentChannel = "in_person" | "telehealth";
export type AppointmentStatus = "scheduled" | "confirmed" | "completed" | "cancelled";

export interface AppointmentDTO extends AuthoredDTO {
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
