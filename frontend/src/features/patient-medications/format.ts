import type {
  MedicationStatementDTO,
  PrescriptionDTO,
  PrescriptionLineDTO,
  PrescriptionStatus,
} from "@/features/patient-medications/types";

export const PRESCRIPTION_STATUS_LABELS: Record<PrescriptionStatus, string> = {
  draft: "Not signed yet",
  signed: "Ready for the pharmacy",
  partially_dispensed: "Partly collected",
  dispensed: "Fully collected",
  cancelled: "Cancelled",
  expired: "Expired",
};

/** Prescriptions the patient can still take to a pharmacy. */
export function isCurrentPrescription(p: Pick<PrescriptionDTO, "status">): boolean {
  return p.status === "signed" || p.status === "partially_dispensed";
}

export interface DispenseProgress {
  dispensed: number;
  prescribed: number;
  remaining: number;
  /** 0–100, clamped. */
  percent: number;
}

export function dispenseProgress(line: Pick<PrescriptionLineDTO, "prescribed_quantity" | "dispensed_quantity_total">): DispenseProgress {
  const prescribed = Math.max(0, line.prescribed_quantity);
  const dispensed = Math.max(0, Math.min(line.dispensed_quantity_total, prescribed));
  const percent = prescribed === 0 ? 0 : Math.round((dispensed / prescribed) * 100);
  return { dispensed, prescribed, remaining: prescribed - dispensed, percent };
}

/** "850 mg · Twice a day with meals · oral" — only the parts that exist. */
export function medicationDetail(
  m: Pick<MedicationStatementDTO, "dose_text" | "frequency" | "route">,
): string {
  return [m.dose_text, m.frequency, m.route].filter((part): part is string => Boolean(part?.trim())).join(" · ");
}

export function isCurrentMedication(m: Pick<MedicationStatementDTO, "status">): boolean {
  return m.status === "active";
}
