/**
 * Public surface of the Patient Dashboard feature (Member 3).
 * Route pages and the other Member 3 features import ONLY from this file.
 */
export { PatientDashboard } from "@/features/patient-dashboard/components/PatientDashboard";
export type { PatientDashboardProps } from "@/features/patient-dashboard/components/PatientDashboard";
export { PatientNav, PATIENT_NAV_ITEMS } from "@/features/patient-dashboard/components/PatientNav";
export type { PatientNavItem } from "@/features/patient-dashboard/components/PatientNav";
export { PatientScope } from "@/features/patient-dashboard/components/PatientScope";
export { RecordItem, RecordList } from "@/features/patient-dashboard/components/RecordList";
export {
  guardDecision,
  WorkspaceRouteGuard,
} from "@/features/patient-dashboard/components/WorkspaceRouteGuard";
export { describeApiError, type ApiErrorView } from "@/features/patient-dashboard/errors";
export {
  formatDateOnly,
  formatDateTime,
  groupByReview,
  SOURCE_TYPE_LABELS,
} from "@/features/patient-dashboard/format";
export {
  createLivePatientCoreApi,
  patientPath,
  type PatientCoreApi,
} from "@/features/patient-dashboard/api";
export {
  createMockPatientCoreApi,
  buildSyntheticSummary,
  SYNTHETIC_PATIENT_IDS,
} from "@/features/patient-dashboard/mocks";
export {
  resolvePatientId,
  usePatientCoreApi,
  usePatientId,
  USE_MOCKS,
  type PatientIdResolution,
} from "@/features/patient-dashboard/hooks";
export type * from "@/features/patient-dashboard/types";
export { PatientShell, Wordmark } from "@/features/patient-dashboard/components/workspace/PatientShell";
export {
  DataSourceTag,
  EmptyState,
  LoadingBlock,
  PageHeader,
  Panel,
  Tag,
} from "@/features/patient-dashboard/components/workspace/primitives";
export {
  CANVAS,
  DISPLAY,
  EYEBROW,
  FOCUS,
  LINK,
  PROVENANCE_STYLE,
  SURFACE,
} from "@/features/patient-dashboard/components/workspace/tokens";
