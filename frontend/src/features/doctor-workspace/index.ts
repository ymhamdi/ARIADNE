/**
 * Public surface of the Doctor Workspace feature (Member 4).
 */
export { PatientRoster } from "@/features/doctor-workspace/components/PatientRoster";
export { PatientBrief } from "@/features/doctor-workspace/components/PatientBrief";
export { ClinicalNoteEditor } from "@/features/doctor-workspace/components/ClinicalNoteEditor";
export { PrescriptionBuilder } from "@/features/doctor-workspace/components/PrescriptionBuilder";
export {
  CLINICIAN_CONDITION_RENDERERS,
  DoctorPatientWorkspace,
} from "@/features/doctor-workspace/components/DoctorPatientWorkspace";
export { createLiveDoctorWorkspaceApi, type DoctorWorkspaceApi } from "@/features/doctor-workspace/api";
export { createMockDoctorWorkspaceApi, SYNTHETIC_DOCTOR_IDS } from "@/features/doctor-workspace/mocks";
export {
  USE_MOCKS,
  useClinicianCoordinationApi,
  useDoctorWorkspaceApi,
} from "@/features/doctor-workspace/hooks";
export type * from "@/features/doctor-workspace/types";
