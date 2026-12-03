import type { DispenseEventDTO, PharmacyPrescriptionDTO } from "@/features/pharmacy-workspace/types";

/**
 * Applies a recorded dispense to the prescription on screen.
 *
 * Member 2's `DispenseEventDTO` returns neither the remaining quantity nor the new prescription
 * status, so both are derived with the server's own rule: a line is done when its total reaches the
 * prescribed quantity, the prescription is done when every line is. `dispense_type: "full"` wins over
 * the arithmetic, because another pharmacy may have dispensed since this prescription was verified.
 */
export function applyDispense(
  prescription: PharmacyPrescriptionDTO,
  event: DispenseEventDTO,
): PharmacyPrescriptionDTO {
  const lines = prescription.lines.map((line) => {
    if (line.id !== event.prescription_line_id) return line;
    const total =
      event.dispense_type === "full"
        ? line.prescribed_quantity
        : line.dispensed_quantity_total + event.dispensed_quantity;
    return {
      ...line,
      dispensed_quantity_total: total,
      remaining_quantity: Math.max(0, line.prescribed_quantity - total),
    };
  });
  return {
    ...prescription,
    status: lines.every((line) => line.remaining_quantity === 0) ? "dispensed" : "partially_dispensed",
    lines,
  };
}
