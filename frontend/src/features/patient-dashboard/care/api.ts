/**
 * Care tasks & appointments adapter (Member 3). Calls Member 4's endpoints from
 * docs/contracts/api-contracts.md through Member 1's `apiRequest`:
 * - GET   /patients/{patient_id}/care-tasks
 * - PATCH /care-tasks/{task_id}
 * - GET   /patients/{patient_id}/appointments?upcoming=true
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import { patientPath } from "@/features/patient-dashboard/api";
import type {
  AppointmentDTO,
  CareTaskDTO,
  CareTaskPatientUpdate,
} from "@/features/patient-dashboard/care/types";

/** Largest page the contract allows; a patient's open tasks fit in one page. */
export const CARE_PAGE_LIMIT = 100;

export interface CareApi {
  /** True for the synthetic MOCK_ADAPTER — screens label mock data as such. */
  readonly isMock: boolean;
  listCareTasks(patientId: string): Promise<CareTaskDTO[]>;
  updateCareTask(taskId: string, body: CareTaskPatientUpdate): Promise<CareTaskDTO>;
  listAppointments(patientId: string, options?: { upcoming?: boolean }): Promise<AppointmentDTO[]>;
}

export function createLiveCareApi(ctx: ApiClientContext): CareApi {
  return {
    isMock: false,
    async listCareTasks(patientId) {
      const body = await apiRequest<PaginatedResponse<CareTaskDTO>>(
        `${patientPath(patientId, "care-tasks")}?limit=${CARE_PAGE_LIMIT}`,
        { method: "GET" },
        ctx,
      );
      return body.items;
    },
    updateCareTask(taskId, body) {
      return apiRequest<CareTaskDTO>(
        `/care-tasks/${encodeURIComponent(taskId)}`,
        { method: "PATCH", body: JSON.stringify(body) },
        ctx,
      );
    },
    async listAppointments(patientId, options = {}) {
      const params = new URLSearchParams({ limit: String(CARE_PAGE_LIMIT) });
      if (options.upcoming) params.set("upcoming", "true");
      const body = await apiRequest<PaginatedResponse<AppointmentDTO>>(
        `${patientPath(patientId, "appointments")}?${params.toString()}`,
        { method: "GET" },
        ctx,
      );
      return body.items;
    },
  };
}
