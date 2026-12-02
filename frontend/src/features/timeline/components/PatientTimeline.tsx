"use client";

import React, { useState } from "react";
import { History } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import {
  DataSourceTag,
  DISPLAY,
  EmptyState,
  LoadingBlock,
  PageHeader,
  describeApiError,
} from "@/features/patient-dashboard";
import type { TimelineApi } from "@/features/timeline/api";
import { TIMELINE_FILTERS } from "@/features/timeline/filters";
import { dayKey, dayParts, formatDayHeading } from "@/features/timeline/format";
import { DEFAULT_PAGE_SIZE, useTimeline } from "@/features/timeline/hooks";
import { EventNode } from "@/features/timeline/components/EventIcon";
import { ProvenanceLegend } from "@/features/timeline/components/ProvenanceLegend";
import { TimelineEventItem } from "@/features/timeline/components/TimelineEventItem";
import { TimelineFilterChips } from "@/features/timeline/components/TimelineFilterChips";
import type { TimelineEventDTO, TimelineFilter } from "@/features/timeline/types";

export interface PatientTimelineProps {
  patientId: string;
  api: TimelineApi;
  pageSize?: number;
  initialFilter?: TimelineFilter;
}

interface DayGroup {
  key: string;
  heading: string;
  firstTime: string;
  events: TimelineEventDTO[];
}

/** Events arrive newest first; consecutive events on the same Tunis calendar day share a heading. */
function groupByDay(events: TimelineEventDTO[]): DayGroup[] {
  const groups: DayGroup[] = [];
  for (const event of events) {
    const key = dayKey(event.event_time);
    const last = groups[groups.length - 1];
    if (last && last.key === key) last.events.push(event);
    else
      groups.push({
        key,
        heading: formatDayHeading(event.event_time),
        firstTime: event.event_time,
        events: [event],
      });
  }
  return groups;
}

export function PatientTimeline({
  patientId,
  api,
  pageSize = DEFAULT_PAGE_SIZE,
  initialFilter = "all",
}: PatientTimelineProps) {
  const [filter, setFilter] = useState<TimelineFilter>(initialFilter);
  const { state, loadMore, retry } = useTimeline(api, patientId, filter, pageSize);
  const option = TIMELINE_FILTERS.find((f) => f.id === filter) ?? TIMELINE_FILTERS[0];

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Medical history"
        title="Your timeline"
        description="Everything recorded about your care, newest first. Each event shows where it came from and whether a clinician or you have confirmed it."
        aside={api.isMock ? <DataSourceTag /> : undefined}
      />

      <div className="space-y-3">
        <TimelineFilterChips value={filter} onChange={setFilter} />
        <ProvenanceLegend />
      </div>

      {state.status === "loading" && <LoadingBlock label="Loading your timeline…" rows={4} />}

      {state.status === "error" && (
        <ErrorAlert error={state.error} actionLabel="Try again" onAction={retry} />
      )}

      {state.status === "ready" && state.events.length === 0 && (
        <EmptyState icon={<History />} title={
          state.hasMore
            ? `No ${option.label} events among the most recent events checked so far.`
            : option.emptyText
        }>
          {state.hasMore ? "Older events may still match. Load more to keep looking." : undefined}
        </EmptyState>
      )}

      {state.status === "ready" && (state.events.length > 0 || state.hasMore) && (
        <>
          {state.events.length > 0 && (
            <ol aria-label="Timeline" className="space-y-8">
              {groupByDay(state.events).map((group) => (
                <DaySection key={group.key} group={group} />
              ))}
            </ol>
          )}

          <div className="flex flex-col items-center gap-3 border-t border-stone-200/80 pt-6">
            <p className="text-xs text-stone-500" aria-live="polite">
              {state.total !== null
                ? `Showing ${state.events.length} of ${state.total} events`
                : `Showing ${state.events.length} events`}
            </p>
            {state.loadMoreError !== null && (
              <ErrorAlert error={state.loadMoreError} className="w-full" />
            )}
            {state.hasMore && (
              <Button variant="secondary" onClick={() => void loadMore()} disabled={state.loadingMore}>
                {state.loadingMore ? "Loading…" : "Show older events"}
              </Button>
            )}
          </div>
        </>
      )}
    </div>
  );
}

/** One calendar day: a date column on wide screens, then a rail of event nodes and cards. */
function DaySection({ group }: { group: DayGroup }) {
  const parts = dayParts(group.firstTime);
  return (
    <li className="grid gap-3 sm:grid-cols-[7.5rem_1fr] sm:gap-6">
      <div className="sm:pt-1">
        <h2 className="sr-only">{group.heading}</h2>
        {parts ? (
          <div aria-hidden="true" className="flex items-baseline gap-2 sm:sticky sm:top-24 sm:block">
            <p className="text-xs font-medium uppercase tracking-[0.08em] text-stone-500">{parts.label}</p>
            <p className={`${DISPLAY} text-2xl font-medium leading-none text-stone-900 sm:mt-1 sm:text-[2rem]`}>
              {parts.day}
            </p>
            <p className="text-xs text-stone-500 sm:mt-1">{parts.monthYear}</p>
          </div>
        ) : (
          <p aria-hidden="true" className="text-sm text-stone-500">
            {group.heading}
          </p>
        )}
      </div>
      <ol className="relative space-y-3">
        <span
          aria-hidden="true"
          className="absolute bottom-2 left-4 top-2 w-px -translate-x-1/2 bg-stone-200"
        />
        {group.events.map((event) => (
          <li key={event.id} className="relative flex gap-3 sm:gap-4">
            <div className="relative z-[1] pt-3.5">
              <EventNode eventType={event.event_type} status={event.verification_status} />
            </div>
            <div className="min-w-0 flex-1">
              <TimelineEventItem event={event} />
            </div>
          </li>
        ))}
      </ol>
    </li>
  );
}

function ErrorAlert({
  error,
  actionLabel,
  onAction,
  className,
}: {
  error: unknown;
  actionLabel?: string;
  onAction?: () => void;
  className?: string;
}) {
  const view = describeApiError(error);
  return (
    <Alert tone={view.tone} title={view.title} className={className}>
      <p>{view.message}</p>
      {onAction && actionLabel && (
        <Button variant="secondary" size="sm" className="mt-3" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </Alert>
  );
}
