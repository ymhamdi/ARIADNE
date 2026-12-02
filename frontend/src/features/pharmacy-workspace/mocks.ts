/**
 * MOCK_ADAPTER — synthetic pharmacy data for local development and tests.
 *
 * NOT a real integration (AGENTS.md rule 13); all values are fabricated (rule 5). It enforces the
 * same integrity rules Member 2's medication module must enforce (workflow doc §3): no
 * over-dispensing, no dispensing on closed prescriptions, idempotent submits, and one generic
 * error for a wrong code or an unknown prescription so ids cannot be probed.
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import type { PharmacyApi } from "@/features/pharmacy-workspace/api";
import type {
  DispenseEventDTO,
  PharmacyDispenseRecordDTO,
  PharmacyPrescriptionDTO,
  ReviewFlagDTO,
} from "@/features/pharmacy-workspace/types";

export const MOCK_ADAPTER = true;

export const SYNTHETIC_RX = {
  prescriptionId: "00000000-0000-4000-8000-00000000f001",
  code: "WC-DEMO-7Q4K",
  pharmacyId: "00000000-0000-4000-8000-00000000f0a1",
  pharmacistId: "00000000-0000-4000-8000-00000000f0b1",
} as const;

const DAY_MS = 24 * 60 * 60 * 1000;

export function buildSyntheticPrescription(now: Date = new Date()): PharmacyPrescriptionDTO {
  return {
    prescription_id: SYNTHETIC_RX.prescriptionId,
    issued_at: new Date(now.getTime() - DAY_MS).toISOString(),
    valid_until: new Date(now.getTime() + 29 * DAY_MS).toISOString(),
    status: "signed",
    patient_reference: "S. S.",
    prescriber_name: "Dr Amel Synthetic",
    prescriber_org_name: "Synthetic Clinic Beja",
    lines: [
      {
        line_id: "00000000-0000-4000-8000-00000000f101",
        drug_name: "Metformin (synthetic)",
        dose_text: "850 mg",
        route: "oral",
        frequency: "twice daily",
        prescribed_quantity: 90,
        remaining_quantity: 90,
      },
      {
        line_id: "00000000-0000-4000-8000-00000000f102",
        drug_name: "Amlodipine (synthetic)",
        dose_text: "5 mg",
        route: "oral",
        frequency: "once daily",
        prescribed_quantity: 30,
        remaining_quantity: 30,
      },
    ],
    allergy_alert: ["Penicillin"],
  };
}

export interface MockPharmacyOptions {
  now?: () => Date;
  prescription?: PharmacyPrescriptionDTO;
  code?: string;
}

export function createMockPharmacyApi(options: MockPharmacyOptions = {}): PharmacyApi {
  const now = options.now ?? (() => new Date());
  const rx = structuredClone(options.prescription ?? buildSyntheticPrescription(now()));
  const code = options.code ?? SYNTHETIC_RX.code;
  const usedKeys = new Set<string>();
  const history: PharmacyDispenseRecordDTO[] = [];
  let seq = 0;
  const nextId = () => `00000000-0000-4000-b000-${(++seq).toString(16).padStart(12, "0")}`;

  function notVerified(): never {
    throw new WaselCareApiError(403, "ACCESS_DENIED_SCOPE", "The prescription could not be verified.");
  }

  return {
    isMock: true,
    async verifyPrescription(body) {
      const codeOk = body.verification_code.trim().toUpperCase() === code;
      if (body.prescription_id.trim() !== rx.prescription_id || !codeOk) notVerified();
      return structuredClone(rx);
    },
    async recordDispense(prescriptionId, body): Promise<DispenseEventDTO> {
      if (prescriptionId !== rx.prescription_id) notVerified();
      if (usedKeys.has(body.idempotency_key)) {
        throw new WaselCareApiError(409, "DUPLICATE_RESOURCE", "This dispense was already recorded.");
      }
      if (["cancelled", "expired", "dispensed", "draft"].includes(rx.status)) {
        throw new WaselCareApiError(
          400,
          "INVALID_STATE_TRANSITION",
          `A '${rx.status}' prescription cannot be dispensed.`,
        );
      }
      const line = rx.lines.find((l) => l.line_id === body.line_id);
      if (!line) throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "Prescription line not found.");
      if (!Number.isInteger(body.dispensed_quantity) || body.dispensed_quantity < 1) {
        throw new WaselCareApiError(400, "VALIDATION_ERROR", "Quantity must be at least 1.");
      }
      if (body.dispensed_quantity > line.remaining_quantity) {
        throw new WaselCareApiError(
          400,
          "VALIDATION_ERROR",
          `Only ${line.remaining_quantity} remain on this line.`,
          { remaining_quantity: line.remaining_quantity },
        );
      }
      usedKeys.add(body.idempotency_key);
      line.remaining_quantity -= body.dispensed_quantity;
      const allDone = rx.lines.every((l) => l.remaining_quantity === 0);
      rx.status = allDone ? "dispensed" : "partially_dispensed";
      const event: DispenseEventDTO = {
        id: nextId(),
        prescription_id: rx.prescription_id,
        line_id: line.line_id,
        dispensed_quantity: body.dispensed_quantity,
        dispense_type: line.remaining_quantity === 0 ? "full" : "partial",
        remaining_quantity: line.remaining_quantity,
        prescription_status: rx.status,
        dispensed_at: now().toISOString(),
      };
      history.unshift({
        dispense_id: event.id,
        prescription_id: rx.prescription_id,
        dispensed_at: event.dispensed_at,
        drug_name: line.drug_name,
        dose_text: line.dose_text,
        quantity_dispensed: event.dispensed_quantity,
        remaining_quantity: event.remaining_quantity,
        dispense_type: event.dispense_type,
        dispensed_by_user_id: SYNTHETIC_RX.pharmacistId,
        patient_reference: rx.patient_reference,
      });
      return event;
    },
    async createReviewFlag(prescriptionId, body): Promise<ReviewFlagDTO> {
      if (prescriptionId !== rx.prescription_id) notVerified();
      return { id: nextId(), prescription_id: prescriptionId, status: "open", ...body };
    },
    async getDispenseHistory(limit = 20, offset = 0) {
      return {
        pharmacy_org_id: SYNTHETIC_RX.pharmacyId,
        items: history.slice(offset, offset + limit),
        total: history.length,
        limit,
        offset,
        has_more: offset + limit < history.length,
        is_mock: true,
      };
    },
  };
}
