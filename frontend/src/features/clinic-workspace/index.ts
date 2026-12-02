/**
 * Public surface of the Clinic Workspace feature (Member 4).
 */
export { ClinicWorkspace } from "@/features/clinic-workspace/components/ClinicWorkspace";
export { ProvisionalPatientForm } from "@/features/clinic-workspace/components/ProvisionalPatientForm";
export {
  CareTeamAssignmentForm,
  ROLE_PRESETS,
} from "@/features/clinic-workspace/components/CareTeamAssignmentForm";
export { AppointmentScheduler } from "@/features/clinic-workspace/components/AppointmentScheduler";
export { createLiveClinicApi, type ClinicApi } from "@/features/clinic-workspace/api";
export { createMockClinicApi, SYNTHETIC_CLINIC } from "@/features/clinic-workspace/mocks";
export { USE_MOCKS, useClinicApi, useClinicCoordinationApi } from "@/features/clinic-workspace/hooks";
export type * from "@/features/clinic-workspace/types";
