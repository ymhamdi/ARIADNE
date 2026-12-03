/**
 * MOCK_ADAPTER — synthetic pharmacy data for local development and tests.
 *
 * NOT a real integration (AGENTS.md rule 13); all values are fabricated (rule 5). It answers with the
 * same shapes, status codes and order of checks as Member 2's `medication` service: case-sensitive
 * code re-checked on every dispense, 400 for cancelled or expired prescriptions, 409 for a replayed
 * idempotency key, 400 for over-dispensing. Review requests exist only here: Member 2 has no endpoint.
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import type { PharmacyApi } from "@/features/pharmacy-workspace/api";
import { applyDispense } from "@/features/pharmacy-workspace/dispense";
import type {
  DispenseEventDTO,
  PharmacyDispenseRecordDTO,
  PharmacyPrescriptionDTO,
  ReviewFlagCreate,
  ReviewFlagDTO,
} from "@/features/pharmacy-workspace/types";

export const MOCK_ADAPTER = true;

export const SYNTHETIC_RX = {
  prescriptionId: "00000000-0000-4000-8000-00000000f001",
  /** Same length and alphabet as a real code, so the screens are exercised with a realistic one. */
  code: "SYNTHETIC-demo-code_not-a-real-prescription",
  pharmacyId: "00000000-0000-4000-8000-00000000f0a1",
  pharmacistId: "00000000-0000-4000-8000-00000000f0b1",
} as const;

const DAY_MS = 24 * 60 * 60 * 1000;

export function buildSyntheticPrescription(now: Date = new Date()): PharmacyPrescriptionDTO {
  return {
    prescription_id: SYNTHETIC_RX.prescriptionId,
    status: "signed",
    issued_at: new Date(now.getTime() - DAY_MS).toISOString(),
    valid_until: new Date(now.getTime() + 29 * DAY_MS).toISOString(),
    prescriber_name: "Dr Amel Synthetic",
    organization_name: "Synthetic Clinic Beja",
    patient_initials: "S. S.",
    severe_drug_allergy_warnings: ["Penicillin"],
    lines: [
      {
        id: "00000000-0000-4000-8000-00000000f101",
        drug_name: "Metformin (synthetic)",
        drug_code: null,
        dose_text: "850 mg",
        route: "oral",
        frequency: "twice daily",
        prescribed_quantity: 90,
        dispensed_quantity_total: 0,
        remaining_quantity: 90,
        duration_text: "45 days",
        instructions: "Take with meals",
      },
      {
        id: "00000000-0000-4000-8000-00000000f102",
        drug_name: "Amlodipine (synthetic)",
        drug_code: null,
        dose_text: "5 mg",
        route: "oral",
        frequency: "once daily",
        prescribed_quantity: 30,
        dispensed_quantity_total: 0,
        remaining_quantity: 30,
        duration_text: null,
        instructions: null,
      },
    ],
  };
}

export interface MockPharmacyOptions {
  now?: () => Date;
  prescription?: PharmacyPrescriptionDTO;
  code?: string;
}

export function createMockPharmacyApi(options: MockPharmacyOptions = {}): PharmacyApi {
  const now = options.now ?? (() => new Date());
  let rx = structuredClone(options.prescription ?? buildSyntheticPrescription(now()));
  const code = options.code ?? SYNTHETIC_RX.code;
  const usedKeys = new Set<string>();
  const history: PharmacyDispenseRecordDTO[] = [];
  let seq = 0;
  const nextId = () => `00000000-0000-4000-b000-${(++seq).toString(16).padStart(12, "0")}`;

  function check(prescriptionId: string, verificationCode: string): void {
    if (prescriptionId !== rx.prescription_id) {
      throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "Prescription not found");
    }
    if (verificationCode !== code) {
      throw new WaselCareApiError(403, "ACCESS_DENIED_SCOPE", "Invalid prescription verification code");
    }
    if (rx.status === "cancelled" || rx.status === "expired") {
      throw new WaselCareApiError(
        400,
        "INVALID_STATE_TRANSITION",
        `Prescription is ${rx.status} and cannot be verified or dispensed`,
      );
    }
    if (rx.valid_until !== null && new Date(rx.valid_until).getTime() <= now().getTime()) {
      throw new WaselCareApiError(400, "INVALID_STATE_TRANSITION", "Prescription has expired");
    }
  }

  return {
    isMock: true,
    async verifyPrescription(body) {
      check(body.prescription_id, body.verification_code);
      return structuredClone(rx);
    },
    async recordDispense(prescriptionId, body): Promise<DispenseEventDTO> {
      check(prescriptionId, body.verification_code);
      if (usedKeys.has(body.idempotency_key)) {
        throw new WaselCareApiError(409, "DUPLICATE_RESOURCE", "Duplicate dispense event idempotency key");
      }
      const line = rx.lines.find((l) => l.id === body.prescription_line_id);
      if (!line) {
        throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "Prescription line not found on this prescription");
      }
      if (!Number.isInteger(body.dispensed_quantity) || body.dispensed_quantity < 1) {
        throw new WaselCareApiError(422, "VALIDATION_ERROR", "Quantity must be at least 1.");
      }
      if (body.dispensed_quantity > line.remaining_quantity) {
        throw new WaselCareApiError(
          400,
          "VALIDATION_ERROR",
          `Cannot dispense ${body.dispensed_quantity}; only ${line.remaining_quantity} remaining`,
        );
      }
      usedKeys.add(body.idempotency_key);
      const event: DispenseEventDTO = {
        id: nextId(),
        prescription_line_id: line.id,
        pharmacy_org_id: SYNTHETIC_RX.pharmacyId,
        pharmacist_user_id: SYNTHETIC_RX.pharmacistId,
        dispensed_quantity: body.dispensed_quantity,
        dispense_type: body.dispensed_quantity === line.remaining_quantity ? "full" : "partial",
        dispensed_at: now().toISOString(),
        idempotency_key: body.idempotency_key,
        notes: body.notes ?? null,
      };
      rx = applyDispense(rx, event);
      history.unshift({
        dispense_id: event.id,
        prescription_id: rx.prescription_id,
        dispensed_at: event.dispensed_at,
        drug_name: line.drug_name,
        dose_text: line.dose_text,
        quantity_dispensed: event.dispensed_quantity,
        remaining_quantity: line.remaining_quantity - event.dispensed_quantity,
        dispense_type: event.dispense_type,
        dispensed_by_user_id: event.pharmacist_user_id,
        patient_reference: rx.patient_initials ?? "—",
      });
      return event;
    },
    createReviewFlag: async (prescriptionId: string, body: ReviewFlagCreate): Promise<ReviewFlagDTO> => {
      if (prescriptionId !== rx.prescription_id) {
        throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "Prescription not found");
      }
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
