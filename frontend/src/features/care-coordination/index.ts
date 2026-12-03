/**
 * Public surface of the Care Coordination feature (Member 4).
 * Other features (doctor workspace, Member 3's patient views) import ONLY from this file.
 */
export { CareTaskBoard } from "@/features/care-coordination/components/CareTaskBoard";
export type { CareTaskBoardProps } from "@/features/care-coordination/components/CareTaskBoard";
export { CareTaskForm } from "@/features/care-coordination/components/CareTaskForm";
export type { CareTaskFormProps } from "@/features/care-coordination/components/CareTaskForm";
export { CarePlanPanel } from "@/features/care-coordination/components/CarePlanPanel";
export type {
  CarePlanPanelProps,
  ConditionCaseOption,
} from "@/features/care-coordination/components/CarePlanPanel";
export { ReferralPanel } from "@/features/care-coordination/components/ReferralPanel";
export type { ReferralPanelProps } from "@/features/care-coordination/components/ReferralPanel";
export { TaskStatusBadge } from "@/features/care-coordination/components/TaskStatusBadge";
export {
  formatDate,
  formatDateTime,
  TASK_STATUS_LABELS,
  TASK_TYPE_LABELS,
} from "@/features/care-coordination/components/format";
export {
  createLiveCoordinationApi,
  dueDateToIso,
  localInputToIso,
  type CoordinationApi,
} from "@/features/care-coordination/api";
export { buildSyntheticTasks, createMockCoordinationApi } from "@/features/care-coordination/mocks";
export type * from "@/features/care-coordination/types";
