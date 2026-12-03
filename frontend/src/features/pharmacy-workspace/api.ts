/**
 * Pharmacy workspace API adapter (Member 4).
 *
 * Least privilege by construction: this adapter can only reach the prescription-verification and
 * dispensing endpoints plus the pharmacy's own dispense log. It has NO method that could request
 * `/patients/*`, documents, timelines or condition records.
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type {
  DispenseEventCreate,
  DispenseEventDTO,
  PharmacyDispenseHistoryDTO,
  PharmacyPrescriptionDTO,
  ReviewFlagCreate,
  ReviewFlagDTO,
  VerifyPrescriptionRequest,
} from "@/features/pharmacy-workspace/types";

export interface PharmacyApi {
  readonly isMock: boolean;
  verifyPrescription(body: VerifyPrescriptionRequest): Promise<PharmacyPrescriptionDTO>;
  recordDispense(prescriptionId: string, body: DispenseEventCreate): Promise<DispenseEventDTO>;
  /**
   * `null` when the backend has no such endpoint. Member 2's module does not offer
   * `POST /prescriptions/{id}/review-flags` yet (see docs/modules/pharmacy-workspace/AGENT_GUIDE.md),
   * so the live adapter has none and the screen says so instead of failing on submit.
   */
  readonly createReviewFlag:
    | ((prescriptionId: string, body: ReviewFlagCreate) => Promise<ReviewFlagDTO>)
    | null;
  getDispenseHistory(limit?: number, offset?: number): Promise<PharmacyDispenseHistoryDTO>;
}

export function createLivePharmacyApi(ctx: ApiClientContext): PharmacyApi {
  const dispensing: ApiClientContext = { ...ctx, purpose: "dispensing" };
  const post = <T,>(path: string, body: unknown) =>
    apiRequest<T>(path, { method: "POST", body: JSON.stringify(body) }, dispensing);
  return {
    isMock: false,
    verifyPrescription: (body) => post("/pharmacy/prescriptions/verify", body),
    recordDispense: (prescriptionId, body) =>
      post(`/prescriptions/${encodeURIComponent(prescriptionId)}/dispense-events`, body),
    createReviewFlag: null,
    getDispenseHistory: (limit = 20, offset = 0) =>
      apiRequest<PharmacyDispenseHistoryDTO>(
        `/workspaces/pharmacy/dispense-history?limit=${limit}&offset=${offset}`,
        {},
        dispensing,
      ),
  };
}

export function newIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `idem-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}
