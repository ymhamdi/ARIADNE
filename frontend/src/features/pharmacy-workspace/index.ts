/**
 * Public surface of the Pharmacy Workspace feature (Member 4).
 */
export { PharmacyWorkspace } from "@/features/pharmacy-workspace/components/PharmacyWorkspace";
export { DispensePanel } from "@/features/pharmacy-workspace/components/DispensePanel";
export { PrescriptionLookup } from "@/features/pharmacy-workspace/components/PrescriptionLookup";
export { ReviewFlagForm } from "@/features/pharmacy-workspace/components/ReviewFlagForm";
export { DispenseHistory } from "@/features/pharmacy-workspace/components/DispenseHistory";
export { createLivePharmacyApi, type PharmacyApi } from "@/features/pharmacy-workspace/api";
export {
  buildSyntheticPrescription,
  createMockPharmacyApi,
  SYNTHETIC_RX,
} from "@/features/pharmacy-workspace/mocks";
export { usePharmacyApi } from "@/features/pharmacy-workspace/hooks";
export type * from "@/features/pharmacy-workspace/types";
