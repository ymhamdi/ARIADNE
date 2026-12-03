/**
 * Patient Medications adapter (Member 3). Calls Member 2's endpoints from api-contracts.md
 * through Member 1's `apiRequest`:
 * - GET  /patients/{patient_id}/medications
 * - POST /patients/{patient_id}/medications   (patient adds a self-reported medicine)
 * - GET  /patients/{patient_id}/prescriptions
 * Request/response shapes are PROVISIONAL (see `types.ts`).
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import { patientPath } from "@/features/patient-dashboard";
import type {
  MedicationStatementCreate,
  MedicationStatementDTO,
  PrescriptionDTO,
} from "@/features/patient-medications/types";

export interface MedicationsApi {
  /** True for the synthetic MOCK_ADAPTER — screens label mock data as such. */
  readonly isMock: boolean;
  listMedications(patientId: string): Promise<MedicationStatementDTO[]>;
  addMedication(patientId: string, body: MedicationStatementCreate): Promise<MedicationStatementDTO>;
  listPrescriptions(patientId: string): Promise<PrescriptionDTO[]>;
}

const PAGE_LIMIT = 100;

/** The pagination envelope is the contract; Member 2's existing lists return plain arrays. Accept both. */
function itemsOf<T>(body: PaginatedResponse<T> | T[]): T[] {
  return Array.isArray(body) ? body : body.items;
}

/** Trims every field and drops empty optional ones, so the server never stores blank strings. */
export function cleanMedicationInput(input: MedicationStatementCreate): MedicationStatementCreate {
  const out: MedicationStatementCreate = { drug_name: input.drug_name.trim() };
  for (const key of ["dose_text", "route", "frequency"] as const) {
    const value = input[key]?.trim();
    if (value) out[key] = value;
  }
  return out;
}

export function createLiveMedicationsApi(ctx: ApiClientContext): MedicationsApi {
  return {
    isMock: false,
    async listMedications(patientId) {
      const body = await apiRequest<PaginatedResponse<MedicationStatementDTO> | MedicationStatementDTO[]>(
        `${patientPath(patientId, "medications")}?limit=${PAGE_LIMIT}`,
        { method: "GET" },
        ctx,
      );
      return itemsOf(body);
    },
    addMedication(patientId, body) {
      return apiRequest<MedicationStatementDTO>(
        patientPath(patientId, "medications"),
        { method: "POST", body: JSON.stringify(cleanMedicationInput(body)) },
        ctx,
      );
    },
    async listPrescriptions(patientId) {
      const body = await apiRequest<PaginatedResponse<PrescriptionDTO> | PrescriptionDTO[]>(
        `${patientPath(patientId, "prescriptions")}?limit=${PAGE_LIMIT}`,
        { method: "GET" },
        ctx,
      );
      return itemsOf(body);
    },
  };
}
