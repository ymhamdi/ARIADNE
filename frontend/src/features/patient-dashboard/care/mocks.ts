/**
 * MOCK_ADAPTER — synthetic care tasks and appointments (Member 3).
 *
 * Every record is invented. Status changes follow Member 4's rules: a patient may only move a
 * task to `in_progress` or `completed`, `status_unknown` is set by the system, and finished tasks
 * cannot change again.
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard/mocks";
import type { CareApi } from "@/features/patient-dashboard/care/api";
import type {
  AppointmentDTO,
  CareTaskDTO,
  CareTaskPatientUpdate,
  CareTaskStatus,
} from "@/features/patient-dashboard/care/types";

const DAY_MS = 24 * 60 * 60 * 1000;

/** Same synthetic case IDs as the timeline mocks, so linked records line up in demo mode. */
export const SYNTHETIC_CARE_CASE_IDS = {
  cancer: "00000000-0000-4000-8000-0000000ca5e1",
  diabetes: SYNTHETIC_PATIENT_IDS.diabetesCaseId,
} as const;

function iso(now: Date, days: number, hourUtc = 8): string {
  const d = new Date(now.getTime() + days * DAY_MS);
  d.setUTCHours(hourUtc, 0, 0, 0);
  return d.toISOString();
}

function authored(now: Date, daysAgo: number) {
  const at = iso(now, -daysAgo);
  return {
    created_by_user_id: SYNTHETIC_PATIENT_IDS.doctorId,
    created_by_role: "clinician" as const,
    organization_id: SYNTHETIC_PATIENT_IDS.clinicId,
    created_at: at,
    updated_at: at,
  };
}

function taskId(n: number): string {
  return `00000000-0000-4000-8000-0000000ca7${n.toString(16).padStart(2, "0")}`;
}

export function buildSyntheticCareTasks(now: Date = new Date()): CareTaskDTO[] {
  const base = {
    patient_id: SYNTHETIC_PATIENT_IDS.patientId,
    care_plan_id: null,
    assigned_to_user_id: null,
    status_note: null,
    status_changed_at: null,
    status_changed_by_user_id: null,
    completed_at: null,
    source_id: null,
  };
  return [
    {
      ...base,
      ...authored(now, 10),
      id: taskId(1),
      condition_case_id: SYNTHETIC_CARE_CASE_IDS.cancer,
      task_type: "lab_test",
      title: "Blood count before the next treatment session",
      description: "Synthetic task. Blood test at any partner lab.",
      due_at: iso(now, -3),
      status: "status_unknown",
      status_changed_at: iso(now, -2),
      source_module: "cancer",
    },
    {
      ...base,
      ...authored(now, 6),
      id: taskId(2),
      condition_case_id: SYNTHETIC_CARE_CASE_IDS.diabetes,
      task_type: "lab_test",
      title: "HbA1c blood test",
      description: "Synthetic task. Fasting is not needed for this test.",
      due_at: iso(now, 5),
      status: "pending",
      source_module: "diabetes",
    },
    {
      ...base,
      ...authored(now, 4),
      id: taskId(3),
      condition_case_id: null,
      task_type: "patient_education",
      title: "Bring your medication list to the next visit",
      description: null,
      due_at: iso(now, 2),
      status: "in_progress",
      status_changed_at: iso(now, -1),
      status_changed_by_user_id: SYNTHETIC_PATIENT_IDS.userId,
      source_module: "manual",
    },
    {
      ...base,
      ...authored(now, 3),
      id: taskId(4),
      condition_case_id: SYNTHETIC_CARE_CASE_IDS.diabetes,
      task_type: "follow_up_visit",
      title: "Eye examination reminder",
      description: "Synthetic task. Yearly retina check.",
      due_at: iso(now, 21),
      status: "pending",
      source_module: "diabetes",
    },
    {
      ...base,
      ...authored(now, 30),
      id: taskId(5),
      condition_case_id: null,
      task_type: "referral_follow_up",
      title: "Book the cardiology appointment",
      description: null,
      due_at: iso(now, -12),
      status: "completed",
      status_changed_at: iso(now, -14),
      status_changed_by_user_id: SYNTHETIC_PATIENT_IDS.userId,
      completed_at: iso(now, -14),
      source_module: "manual",
    },
    {
      ...base,
      ...authored(now, 25),
      id: taskId(6),
      condition_case_id: null,
      task_type: "imaging",
      title: "Chest X-ray",
      description: null,
      due_at: iso(now, -8),
      status: "cancelled",
      status_note: "No longer needed (synthetic).",
      status_changed_at: iso(now, -9),
      source_module: "manual",
    },
  ];
}

export function buildSyntheticAppointments(now: Date = new Date()): AppointmentDTO[] {
  const base = {
    patient_id: SYNTHETIC_PATIENT_IDS.patientId,
    clinician_user_id: SYNTHETIC_PATIENT_IDS.doctorId,
  };
  return [
    {
      ...base,
      ...authored(now, 7),
      id: "00000000-0000-4000-8000-00000000a991",
      condition_case_id: SYNTHETIC_CARE_CASE_IDS.cancer,
      start_at: iso(now, 2, 9),
      duration_minutes: 30,
      channel: "in_person",
      location: "Synthetic Oncology Clinic, Tunis",
      reason: "Treatment follow-up",
      status: "confirmed",
    },
    {
      ...base,
      ...authored(now, 5),
      id: "00000000-0000-4000-8000-00000000a992",
      condition_case_id: SYNTHETIC_CARE_CASE_IDS.diabetes,
      start_at: iso(now, 12, 13),
      duration_minutes: 20,
      channel: "telehealth",
      location: null,
      reason: "Diabetes review",
      status: "scheduled",
    },
    {
      ...base,
      ...authored(now, 40),
      id: "00000000-0000-4000-8000-00000000a993",
      condition_case_id: null,
      start_at: iso(now, -20, 10),
      duration_minutes: 30,
      channel: "in_person",
      location: "Synthetic Family Practice, Ariana",
      reason: "General check-up",
      status: "completed",
    },
  ];
}

/** Transitions a patient may make by hand (Member 4's `ROLE_TASK_TARGETS` and `TASK_TRANSITIONS`). */
const PATIENT_ALLOWED_FROM: Record<CareTaskPatientUpdate["status"], CareTaskStatus[]> = {
  in_progress: ["pending", "status_unknown"],
  completed: ["pending", "in_progress", "status_unknown"],
};

export interface MockCareOptions {
  tasks?: CareTaskDTO[];
  appointments?: AppointmentDTO[];
  now?: () => Date;
}

export function createMockCareApi(options: MockCareOptions = {}): CareApi {
  const now = options.now ?? (() => new Date());
  const tasks = (options.tasks ?? buildSyntheticCareTasks(now())).map((t) => ({ ...t }));
  const appointments = (options.appointments ?? buildSyntheticAppointments(now())).map((a) => ({ ...a }));

  function assertPatient(patientId: string) {
    if (patientId !== SYNTHETIC_PATIENT_IDS.patientId) {
      throw new WaselCareApiError(403, "ACCESS_DENIED_RELATIONSHIP", "MOCK_ADAPTER: no relationship with this patient.");
    }
  }

  return {
    isMock: true,
    async listCareTasks(patientId) {
      assertPatient(patientId);
      return tasks.map((t) => ({ ...t }));
    },
    async updateCareTask(taskIdToUpdate, body) {
      const task = tasks.find((t) => t.id === taskIdToUpdate);
      if (!task) throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "MOCK_ADAPTER: care task not found.");
      if (!PATIENT_ALLOWED_FROM[body.status]?.includes(task.status)) {
        throw new WaselCareApiError(
          400,
          "INVALID_STATE_TRANSITION",
          `A care task cannot move from '${task.status}' to '${body.status}'.`,
          { from: task.status, to: body.status },
        );
      }
      const at = now().toISOString();
      task.status = body.status;
      task.status_note = body.status_note ?? task.status_note;
      task.status_changed_at = at;
      task.status_changed_by_user_id = SYNTHETIC_PATIENT_IDS.userId;
      task.updated_at = at;
      if (body.status === "completed") task.completed_at = at;
      return { ...task };
    },
    async listAppointments(patientId, opts = {}) {
      assertPatient(patientId);
      const list = opts.upcoming
        ? appointments.filter((a) => new Date(a.start_at) >= now() && a.status !== "cancelled")
        : appointments;
      return [...list].sort((a, b) => a.start_at.localeCompare(b.start_at)).map((a) => ({ ...a }));
    },
  };
}
