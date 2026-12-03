/**
 * Care Coordination API adapter (Member 4).
 *
 * `createLiveCoordinationApi` calls the contract endpoints through Member 1's shared `apiRequest`
 * client, which carries the JWT + `X-Active-Role` / `X-Organization-Id` context. Authorization is
 * enforced by the backend; the UI only hides buttons a role could never use.
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import type {
  AppointmentCreate,
  AppointmentDTO,
  CarePlanCreate,
  CarePlanDTO,
  CareTaskCreate,
  CareTaskDTO,
  CareTaskUpdate,
  ReferralCreate,
  ReferralDTO,
} from "@/features/care-coordination/types";

export interface CoordinationApi {
  /** True for the synthetic MOCK_ADAPTER — screens label mock data as such. */
  readonly isMock: boolean;
  listCarePlans(patientId: string): Promise<CarePlanDTO[]>;
  createCarePlan(patientId: string, body: CarePlanCreate): Promise<CarePlanDTO>;
  listTasks(patientId: string): Promise<CareTaskDTO[]>;
  createTask(patientId: string, body: CareTaskCreate): Promise<CareTaskDTO>;
  updateTask(taskId: string, body: CareTaskUpdate): Promise<CareTaskDTO>;
  listAppointments(patientId: string, upcomingOnly?: boolean): Promise<AppointmentDTO[]>;
  createAppointment(patientId: string, body: AppointmentCreate): Promise<AppointmentDTO>;
  listReferrals(patientId: string): Promise<ReferralDTO[]>;
  createReferral(patientId: string, body: ReferralCreate): Promise<ReferralDTO>;
}

/** Max page size allowed by the API contract. */
const PAGE_LIMIT = 100;

function patientPath(patientId: string, resource: string): string {
  return `/patients/${encodeURIComponent(patientId)}/${resource}`;
}

export function createLiveCoordinationApi(ctx: ApiClientContext): CoordinationApi {
  async function list<T>(path: string, query = ""): Promise<T[]> {
    const page = await apiRequest<PaginatedResponse<T>>(
      `${path}?limit=${PAGE_LIMIT}${query}`,
      { method: "GET" },
      ctx,
    );
    return page.items;
  }

  function post<T>(path: string, body: unknown): Promise<T> {
    return apiRequest<T>(path, { method: "POST", body: JSON.stringify(body) }, ctx);
  }

  return {
    isMock: false,
    listCarePlans: (patientId) => list<CarePlanDTO>(patientPath(patientId, "care-plans")),
    createCarePlan: (patientId, body) => post(patientPath(patientId, "care-plans"), body),
    listTasks: (patientId) => list<CareTaskDTO>(patientPath(patientId, "care-tasks")),
    createTask: (patientId, body) => post(patientPath(patientId, "care-tasks"), body),
    updateTask: (taskId, body) =>
      apiRequest<CareTaskDTO>(
        `/care-tasks/${encodeURIComponent(taskId)}`,
        { method: "PATCH", body: JSON.stringify(body) },
        ctx,
      ),
    listAppointments: (patientId, upcomingOnly = false) =>
      list<AppointmentDTO>(
        patientPath(patientId, "appointments"),
        upcomingOnly ? "&upcoming=true" : "",
      ),
    createAppointment: (patientId, body) => post(patientPath(patientId, "appointments"), body),
    listReferrals: (patientId) => list<ReferralDTO>(patientPath(patientId, "referrals")),
    createReferral: (patientId, body) => post(patientPath(patientId, "referrals"), body),
  };
}

/** Convert a `<input type="datetime-local">` value (local wall-clock) to an aware UTC ISO string. */
export function localInputToIso(value: string): string | null {
  if (!value) return null;
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? null : parsed.toISOString();
}

/**
 * `<input type="date">` → the end of that day in Tunisia (UTC+1 all year). Due dates never ask for a
 * time: a `datetime-local` field with only the date typed reports an empty value, so the due date
 * used to be dropped without a word.
 */
export function dueDateToIso(value: string): string | null {
  return value ? localInputToIso(`${value}T23:59:00+01:00`) : null;
}
