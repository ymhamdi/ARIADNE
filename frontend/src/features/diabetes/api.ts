/**
 * Diabetes feature API adapter.
 *
 * Calls `/api/v1/condition-cases/{case_id}/diabetes/*` via Member 1's shared `apiRequest`
 * client. Authorization is strictly enforced on the server; `canEdit` is a UI hint only.
 */
import { apiRequest, WaselCareApiError, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import type {
  DiabetesCaseSnapshot,
  DiabetesFollowUpDTO,
  DiabetesProfileDTO,
  DiabetesProfileUpdate,
  DiabetesSymptomReportCreate,
  DiabetesSymptomReportDTO,
  GlucoseReadingCreate,
  GlucoseReadingDTO,
  GlucoseReadingListResponse,
  HbA1cRecordCreate,
  HbA1cRecordDTO,
  TrendWindowDays,
} from "@/features/diabetes/types";

export interface DiabetesApi {
  readonly isMock: boolean;
  loadCase(caseId: string, windowDays?: TrendWindowDays): Promise<DiabetesCaseSnapshot>;
  updateProfile(caseId: string, body: DiabetesProfileUpdate): Promise<DiabetesProfileDTO>;
  createGlucoseReading(caseId: string, body: GlucoseReadingCreate): Promise<GlucoseReadingDTO>;
  createHbA1c(caseId: string, body: HbA1cRecordCreate): Promise<HbA1cRecordDTO>;
  createSymptom(caseId: string, body: DiabetesSymptomReportCreate): Promise<DiabetesSymptomReportDTO>;
}

const PAGE_LIMIT = 100;

function casePath(caseId: string): string {
  return `/condition-cases/${encodeURIComponent(caseId)}/diabetes`;
}

export function createLiveDiabetesApi(ctx: ApiClientContext): DiabetesApi {
  async function listItems<T>(caseId: string, resource: string): Promise<T[]> {
    const page = await apiRequest<PaginatedResponse<T>>(
      `${casePath(caseId)}/${resource}?limit=${PAGE_LIMIT}`,
      { method: "GET" },
      ctx,
    );
    return page.items;
  }

  async function loadProfile(caseId: string): Promise<DiabetesProfileDTO | null> {
    try {
      return await apiRequest<DiabetesProfileDTO>(`${casePath(caseId)}/profile`, { method: "GET" }, ctx);
    } catch (err) {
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
    async loadCase(caseId, windowDays = 14) {
      const [profile, glucosePage, hba1c, symptoms, followUps] = await Promise.all([
        loadProfile(caseId),
        apiRequest<GlucoseReadingListResponse>(
          `${casePath(caseId)}/glucose-readings?days=${windowDays}&limit=${PAGE_LIMIT}`,
          { method: "GET" },
          ctx,
        ),
        listItems<HbA1cRecordDTO>(caseId, "hba1c"),
        listItems<DiabetesSymptomReportDTO>(caseId, "symptoms"),
        listItems<DiabetesFollowUpDTO>(caseId, "follow-ups"),
      ]);
      return {
        profile,
        readings: glucosePage.items,
        trends: glucosePage.trends,
        hba1c,
        symptoms,
        followUps,
      };
    },
    updateProfile(caseId, body) {
      return apiRequest<DiabetesProfileDTO>(
        `${casePath(caseId)}/profile`,
        { method: "PATCH", body: JSON.stringify(body) },
        ctx,
      );
    },
    createGlucoseReading(caseId, body) {
      return apiRequest<GlucoseReadingDTO>(
        `${casePath(caseId)}/glucose-readings`,
        { method: "POST", body: JSON.stringify(body) },
        ctx,
      );
    },
    createHbA1c(caseId, body) {
      return apiRequest<HbA1cRecordDTO>(
        `${casePath(caseId)}/hba1c`,
        { method: "POST", body: JSON.stringify(body) },
        ctx,
      );
    },
    createSymptom(caseId, body) {
      return apiRequest<DiabetesSymptomReportDTO>(
        `${casePath(caseId)}/symptoms`,
        { method: "POST", body: JSON.stringify(body) },
        ctx,
      );
    },
  };
}

export function diabetesMocksEnabled(): boolean {
  return process.env.NEXT_PUBLIC_USE_MOCKS === "true";
}
