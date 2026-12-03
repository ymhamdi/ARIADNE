/**
 * Cancer feature API adapter.
 *
 * `createLiveCancerApi` calls the contract endpoints under
 * `/api/v1/condition-cases/{case_id}/cancer/*` through Member 1's shared `apiRequest` client, which
 * carries the JWT + `X-Active-Role` / `X-Organization-Id` context. All authorization is enforced by
 * the backend; `canEdit` in the UI is only a display hint.
 */
import { apiRequest, WaselCareApiError, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import type {
  CancerCaseSnapshot,
  CancerProfileDTO,
  CancerSymptomReportCreate,
  CancerSymptomReportDTO,
  OncologyFollowUpDTO,
  TreatmentPlanDTO,
  TreatmentSessionDTO,
} from "@/features/cancer/types";

export interface CancerApi {
  /** True for the synthetic MOCK_ADAPTER — the panel labels mock data as such. */
  readonly isMock: boolean;
  loadCase(caseId: string): Promise<CancerCaseSnapshot>;
  createSymptom(caseId: string, body: CancerSymptomReportCreate): Promise<CancerSymptomReportDTO>;
}

/** Max page size allowed by the API contract; the panel shows the first page of each list. */
const PAGE_LIMIT = 100;

function casePath(caseId: string): string {
  return `/condition-cases/${encodeURIComponent(caseId)}/cancer`;
}

export function createLiveCancerApi(ctx: ApiClientContext): CancerApi {
  async function listItems<T>(caseId: string, resource: string): Promise<T[]> {
    const page = await apiRequest<PaginatedResponse<T>>(
      `${casePath(caseId)}/${resource}?limit=${PAGE_LIMIT}`,
      { method: "GET" },
      ctx,
    );
    return page.items;
  }

  async function loadProfile(caseId: string): Promise<CancerProfileDTO | null> {
    try {
      return await apiRequest<CancerProfileDTO>(`${casePath(caseId)}/profile`, { method: "GET" }, ctx);
    } catch (err) {
      // A cancer case without a clinician-recorded profile is "pending", not an error.
      if (
        err instanceof WaselCareApiError &&
        err.status === 404 &&
        err.details?.reason === "profile_not_recorded"
      ) {
        return null;
      }
      throw err;
    }
  }

  return {
    isMock: false,
    async loadCase(caseId) {
      const [profile, plans, sessions, symptoms, followUps] = await Promise.all([
        loadProfile(caseId),
        listItems<TreatmentPlanDTO>(caseId, "treatment-plans"),
        listItems<TreatmentSessionDTO>(caseId, "treatment-sessions"),
        listItems<CancerSymptomReportDTO>(caseId, "symptoms"),
        listItems<OncologyFollowUpDTO>(caseId, "follow-ups"),
      ]);
      return { profile, plans, sessions, symptoms, followUps };
    },
    createSymptom(caseId, body) {
      return apiRequest<CancerSymptomReportDTO>(
        `${casePath(caseId)}/symptoms`,
        { method: "POST", body: JSON.stringify(body) },
        ctx,
      );
    },
  };
}

/** `NEXT_PUBLIC_USE_MOCKS=true` switches the panel to the synthetic MOCK_ADAPTER (TEAM_WORKFLOW §3). */
export function cancerMocksEnabled(): boolean {
  return process.env.NEXT_PUBLIC_USE_MOCKS === "true";
}
