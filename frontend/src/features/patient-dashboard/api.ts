/**
 * Patient Core API adapter for the patient workspace (Member 3).
 *
 * `createLivePatientCoreApi` calls Member 2's contract endpoint through Member 1's shared
 * `apiRequest` client, which carries the JWT + `X-Active-Role` context. The server filters the
 * summary by permission; the UI never widens what it receives.
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type { PatientSummaryDTO } from "@/features/patient-dashboard/types";

export interface PatientCoreApi {
  /** True for the synthetic MOCK_ADAPTER — screens label mock data as such. */
  readonly isMock: boolean;
  getSummary(patientId: string): Promise<PatientSummaryDTO>;
}

export function patientPath(patientId: string, resource: string): string {
  return `/patients/${encodeURIComponent(patientId)}/${resource}`;
}

export function createLivePatientCoreApi(ctx: ApiClientContext): PatientCoreApi {
  return {
    isMock: false,
    getSummary: (patientId) =>
      apiRequest<PatientSummaryDTO>(patientPath(patientId, "summary"), { method: "GET" }, ctx),
  };
}
