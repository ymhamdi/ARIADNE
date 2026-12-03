import type { DataCategory } from "@/lib/types/contracts";
import type { TimelineEventDTO, TimelineFilter } from "@/features/timeline/types";

/** Categories owned by condition modules; everything else is "Core". */
export const CONDITION_CATEGORIES: readonly DataCategory[] = ["cancer", "diabetes"];

export interface TimelineFilterOption {
  id: TimelineFilter;
  label: string;
  emptyText: string;
}

export const TIMELINE_FILTERS: readonly TimelineFilterOption[] = [
  { id: "all", label: "All", emptyText: "Your timeline has no events yet." },
  {
    id: "core",
    label: "Core",
    emptyText: "No general health events yet (documents, visits, prescriptions, tasks).",
  },
  { id: "cancer", label: "Cancer", emptyText: "No cancer-related events." },
  { id: "diabetes", label: "Diabetes", emptyText: "No diabetes-related events." },
];

/**
 * Server-side category for a filter. "Core" has no single backend category, so it is fetched
 * unfiltered and narrowed on the client with `matchesFilter`.
 */
export function serverCategory(filter: TimelineFilter): DataCategory | undefined {
  if (filter === "cancer" || filter === "diabetes") return filter;
  return undefined;
}

/** Category-based, matching the server's `data_category` semantics. */
export function matchesFilter(event: TimelineEventDTO, filter: TimelineFilter): boolean {
  switch (filter) {
    case "all":
      return true;
    case "core":
      return !CONDITION_CATEGORIES.includes(event.data_category);
    case "cancer":
    case "diabetes":
      return event.data_category === filter;
  }
}
