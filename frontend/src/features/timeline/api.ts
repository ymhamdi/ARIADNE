/**
 * Timeline API adapter (Member 3).
 *
 * Calls Member 2's `GET /patients/{patient_id}/timeline` through Member 1's shared `apiRequest`
 * client. The server filters events by the caller's permitted categories.
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import { patientPath } from "@/features/patient-dashboard";
import type { TimelineEventDTO, TimelineQuery } from "@/features/timeline/types";

/** Max page size allowed by the API contract. */
export const TIMELINE_MAX_LIMIT = 100;

export interface TimelineApi {
  /** True for the synthetic MOCK_ADAPTER — screens label mock data as such. */
  readonly isMock: boolean;
  listEvents(patientId: string, query?: TimelineQuery): Promise<PaginatedResponse<TimelineEventDTO>>;
}

export function timelineSearchParams(query: TimelineQuery = {}): URLSearchParams {
  const params = new URLSearchParams();
  if (query.category) params.set("category", query.category);
  if (query.conditionCaseId) params.set("condition_case_id", query.conditionCaseId);
  if (query.limit !== undefined) params.set("limit", String(Math.min(query.limit, TIMELINE_MAX_LIMIT)));
  if (query.offset !== undefined) params.set("offset", String(query.offset));
  return params;
}

export function createLiveTimelineApi(ctx: ApiClientContext): TimelineApi {
  return {
    isMock: false,
    listEvents(patientId, query = {}) {
      const params = timelineSearchParams(query).toString();
      const path = patientPath(patientId, "timeline");
      return apiRequest<PaginatedResponse<TimelineEventDTO>>(
        params ? `${path}?${params}` : path,
        { method: "GET" },
        ctx,
      );
    },
  };
}
