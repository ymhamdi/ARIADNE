/**
 * Public surface of the Patient Medications feature (Member 3).
 * Route pages and other features import ONLY from this file.
 */
export { PatientMedications } from "@/features/patient-medications/components/PatientMedications";
export type { PatientMedicationsProps } from "@/features/patient-medications/components/PatientMedications";
export { MedicationItem } from "@/features/patient-medications/components/MedicationItem";
export {
  PrescriptionCard,
  PrescriptionStatusPill,
} from "@/features/patient-medications/components/PrescriptionCard";
export { AddMedicationForm } from "@/features/patient-medications/components/AddMedicationForm";
export {
  cleanMedicationInput,
  createLiveMedicationsApi,
  type MedicationsApi,
} from "@/features/patient-medications/api";
export {
  buildSyntheticMedications,
  buildSyntheticPrescriptions,
  createMockMedicationsApi,
  SYNTHETIC_MEDICATION_CASE_IDS,
  SYNTHETIC_PRESCRIPTION_IDS,
} from "@/features/patient-medications/mocks";
export { useMedications, useMedicationsApi } from "@/features/patient-medications/hooks";
export {
  dispenseProgress,
  isCurrentMedication,
  isCurrentPrescription,
  medicationDetail,
  PRESCRIPTION_STATUS_LABELS,
} from "@/features/patient-medications/format";
export type * from "@/features/patient-medications/types";
