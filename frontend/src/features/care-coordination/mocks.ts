/**
 * MOCK_ADAPTER — synthetic coordination data for local development and tests.
 *
 * NOT a real integration (AGENTS.md rule 13). Every value is fabricated and must never be replaced
 * with real patient data (AGENTS.md rule 5). It mirrors the server's role rules so the UI behaves
 * the same way before the backend router is mounted.
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import type { CoordinationApi } from "@/features/care-coordination/api";
import type {
  AppointmentDTO,
  CarePlanDTO,
  CareTaskDTO,
  CareTaskStatus,
  CoordinationViewer,
  ReferralDTO,
} from "@/features/care-coordination/types";

export const MOCK_ADAPTER = true;

export const SYNTHETIC_COORDINATION_IDS = {
  patientId: "00000000-0000-4000-8000-0000000000a1",
  doctorId: "00000000-0000-4000-8000-0000000000d1",
  clinicId: "00000000-0000-4000-8000-0000000000c1",
} as const;

const HOUR_MS = 60 * 60 * 1000;
const ROLE_TARGETS: Record<CoordinationViewer, CareTaskStatus[]> = {
  clinician: ["pending", "in_progress", "completed", "cancelled"],
  patient: ["in_progress", "completed"],
  caregiver: ["in_progress", "completed"],
};
const TERMINAL: CareTaskStatus[] = ["completed", "cancelled"];

let counter = 0;
function mockId(): string {
  counter += 1;
  return `00000000-0000-4000-9000-${counter.toString(16).padStart(12, "0")}`;
}

function authored(now: Date) {
  return {
    created_by_user_id: SYNTHETIC_COORDINATION_IDS.doctorId,
    created_by_role: "clinician" as const,
    organization_id: SYNTHETIC_COORDINATION_IDS.clinicId,
    created_at: now.toISOString(),
    updated_at: now.toISOString(),
  };
}

export function buildSyntheticTasks(now: Date = new Date()): CareTaskDTO[] {
  const at = (hours: number) => new Date(now.getTime() + hours * HOUR_MS).toISOString();
  const base = {
    ...authored(now),
    patient_id: SYNTHETIC_COORDINATION_IDS.patientId,
    care_plan_id: null,
    condition_case_id: null,
    assigned_to_user_id: SYNTHETIC_COORDINATION_IDS.patientId,
    status_changed_at: null,
    status_changed_by_user_id: null,
    completed_at: null,
    source_module: "manual" as const,
    source_id: null,
  };
  return [
    {
      ...base,
      id: mockId(),
      task_type: "lab_test",
      title: "Synthetic blood test before next visit (demo)",
      description: "Fasting sample at the local lab.",
      due_at: at(-48),
      status: "status_unknown",
      status_note:
        "Due date passed without a recorded outcome. Follow-up status unknown: please confirm with the patient or the care team.",
      status_changed_at: at(-1),
    },
    {
      ...base,
      id: mockId(),
      task_type: "follow_up_visit",
      title: "Follow-up visit with Dr Amel (demo)",
      description: null,
      due_at: at(24 * 14),
      status: "pending",
      status_note: null,
    },
    {
      ...base,
      id: mockId(),
      task_type: "patient_education",
      title: "Read the synthetic diet leaflet (demo)",
      description: null,
      due_at: null,
      status: "completed",
      status_note: null,
      completed_at: at(-72),
    },
  ];
}

export interface MockCoordinationOptions {
  viewer?: CoordinationViewer;
  tasks?: CareTaskDTO[];
  now?: () => Date;
}

export function createMockCoordinationApi(options: MockCoordinationOptions = {}): CoordinationApi {
  const viewer = options.viewer ?? "clinician";
  const now = options.now ?? (() => new Date());
  const tasks: CareTaskDTO[] = options.tasks ?? buildSyntheticTasks(now());
  const plans: CarePlanDTO[] = [];
  const appointments: AppointmentDTO[] = [];
  const referrals: ReferralDTO[] = [];

  function forbid(message: string, code = "ACCESS_DENIED_ROLE"): never {
    throw new WaselCareApiError(403, code, message, { active_role: viewer });
  }
  function requireClinician(): void {
    if (viewer !== "clinician") forbid(`Role '${viewer}' cannot author coordination items.`);
  }

  const api: CoordinationApi = {
    isMock: true,
    async listCarePlans() {
      return [...plans];
    },
    async createCarePlan(patientId, body) {
      requireClinician();
      const plan: CarePlanDTO = {
        ...authored(now()),
        id: mockId(),
        patient_id: patientId,
        condition_case_id: body.condition_case_id ?? null,
        title: body.title,
        goal_summary: body.goal_summary,
        status: "active",
        start_date: body.start_date ?? now().toISOString().slice(0, 10),
        review_date: body.review_date ?? null,
      };
      plans.push(plan);
      return plan;
    },
    async listTasks(patientId) {
      return tasks.filter((t) => t.patient_id === patientId).map((t) => ({ ...t }));
    },
    async createTask(patientId, body) {
      requireClinician();
      if (body.due_at && new Date(body.due_at).getTime() <= now().getTime()) {
        throw new WaselCareApiError(400, "VALIDATION_ERROR", "due_at must be in the future.", {
          field: "due_at",
        });
      }
      const task: CareTaskDTO = {
        ...authored(now()),
        id: mockId(),
        patient_id: patientId,
        care_plan_id: body.care_plan_id ?? null,
        condition_case_id: body.condition_case_id ?? null,
        task_type: body.task_type,
        title: body.title,
        description: body.description ?? null,
        due_at: body.due_at ?? null,
        assigned_to_user_id: body.assigned_to_user_id ?? null,
        status: "pending",
        status_note: null,
        status_changed_at: null,
        status_changed_by_user_id: null,
        completed_at: null,
        source_module: "manual",
        source_id: null,
      };
      tasks.push(task);
      return { ...task };
    },
    async updateTask(taskId, body) {
      const task = tasks.find((t) => t.id === taskId);
      if (!task) throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "Care task not found.");
      if (body.due_at && viewer !== "clinician") {
        forbid("Only a clinician can re-schedule a care task.", "ACCESS_DENIED_SCOPE");
      }
      let target = body.status;
      if (body.due_at && !target && task.status === "status_unknown") target = "pending";
      if (target) {
        if (!ROLE_TARGETS[viewer].includes(target)) {
          forbid(`Role '${viewer}' cannot set a care task to '${target}'.`, "ACCESS_DENIED_SCOPE");
        }
        if (TERMINAL.includes(task.status) || target === task.status) {
          throw new WaselCareApiError(
            400,
            "INVALID_STATE_TRANSITION",
            `A care task cannot move from '${task.status}' to '${target}'.`,
          );
        }
        task.status = target;
        task.status_changed_at = now().toISOString();
        task.status_note = body.status_note ?? null;
        if (target === "completed") task.completed_at = now().toISOString();
      }
      if (body.due_at) task.due_at = body.due_at;
      return { ...task };
    },
    async listAppointments(patientId, upcomingOnly = false) {
      return appointments.filter(
        (a) =>
          a.patient_id === patientId &&
          (!upcomingOnly || new Date(a.start_at).getTime() >= now().getTime()),
      );
    },
    async createAppointment(patientId, body) {
      if (viewer !== "clinician") forbid(`Role '${viewer}' cannot schedule appointments.`);
      const appointment: AppointmentDTO = {
        ...authored(now()),
        id: mockId(),
        patient_id: patientId,
        clinician_user_id: body.clinician_user_id ?? SYNTHETIC_COORDINATION_IDS.doctorId,
        condition_case_id: body.condition_case_id ?? null,
        start_at: body.start_at,
        duration_minutes: body.duration_minutes ?? 30,
        channel: body.channel,
        location: body.location ?? null,
        reason: body.reason ?? null,
        status: "scheduled",
      };
      appointments.push(appointment);
      return appointment;
    },
    async listReferrals(patientId) {
      return referrals.filter((r) => r.patient_id === patientId);
    },
    async createReferral(patientId, body) {
      requireClinician();
      let followUpTaskId: string | null = null;
      if (body.follow_up_due_at) {
        if (new Date(body.follow_up_due_at).getTime() <= now().getTime()) {
          throw new WaselCareApiError(400, "VALIDATION_ERROR", "follow_up_due_at must be in the future.", {
            field: "follow_up_due_at",
          });
        }
        // Mirrors the server: a linked `referral_follow_up` task is created with the referral.
        const task = await api.createTask(patientId, {
          title: `Specialist visit: ${body.target_specialty}`,
          task_type: "referral_follow_up",
          description: "Created with the referral. Confirm once the visit has happened.",
          due_at: body.follow_up_due_at,
          condition_case_id: body.condition_case_id ?? null,
        });
        followUpTaskId = task.id;
      }
      const referral: ReferralDTO = {
        ...authored(now()),
        id: mockId(),
        patient_id: patientId,
        referring_clinician_id: SYNTHETIC_COORDINATION_IDS.doctorId,
        target_specialty: body.target_specialty,
        destination_org_id: body.destination_org_id ?? null,
        condition_case_id: body.condition_case_id ?? null,
        reason: body.reason,
        status: "requested",
        follow_up_task_id: followUpTaskId,
      };
      referrals.push(referral);
      return referral;
    },
  };
  return api;
}
