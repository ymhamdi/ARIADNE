/**
 * Public surface of the Timeline feature (Member 3).
 * Route pages and other features import ONLY from this file.
 */
export { PatientTimeline } from "@/features/timeline/components/PatientTimeline";
export type { PatientTimelineProps } from "@/features/timeline/components/PatientTimeline";
export { TimelineEventItem } from "@/features/timeline/components/TimelineEventItem";
export { TimelineFilterChips } from "@/features/timeline/components/TimelineFilterChips";
export { ProvenanceLegend } from "@/features/timeline/components/ProvenanceLegend";
export { RecentActivity } from "@/features/timeline/components/RecentActivity";
export type { RecentActivityProps } from "@/features/timeline/components/RecentActivity";
export { EventNode, eventIcon } from "@/features/timeline/components/EventIcon";
export {
  createLiveTimelineApi,
  timelineSearchParams,
  TIMELINE_MAX_LIMIT,
  type TimelineApi,
} from "@/features/timeline/api";
export { createMockTimelineApi, buildSyntheticTimeline, SYNTHETIC_CASE_IDS } from "@/features/timeline/mocks";
export {
  CONDITION_CATEGORIES,
  matchesFilter,
  serverCategory,
  TIMELINE_FILTERS,
} from "@/features/timeline/filters";
export {
  DEFAULT_PAGE_SIZE,
  fetchFilteredPage,
  MAX_PAGES_PER_LOAD,
  mergeEvents,
  useTimeline,
  useTimelineApi,
} from "@/features/timeline/hooks";
export { eventTypeLabel, sourceModuleLabel, CATEGORY_LABELS, dayParts } from "@/features/timeline/format";
export type * from "@/features/timeline/types";
