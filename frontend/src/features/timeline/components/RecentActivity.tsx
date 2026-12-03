"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, History } from "lucide-react";
import { ProvenanceBadge } from "@/components/ui";
import { EmptyState, LINK, Panel, describeApiError } from "@/features/patient-dashboard";
import type { TimelineApi } from "@/features/timeline/api";
import { eventTypeLabel, formatDayHeading, formatTime } from "@/features/timeline/format";
import { useTimeline } from "@/features/timeline/hooks";
import { EventNode } from "@/features/timeline/components/EventIcon";

export interface RecentActivityProps {
  patientId: string;
  api: TimelineApi;
  /** How many of the newest events to show. */
  limit?: number;
}

/** The newest timeline events, composed into the dashboard by the route page. */
export function RecentActivity({ patientId, api, limit = 4 }: RecentActivityProps) {
  const { state, retry } = useTimeline(api, patientId, "all", limit);

  return (
    <Panel
      id="recent-activity"
      eyebrow="Timeline"
      title="Recent activity"
      action={
        <Link href="/patient/timeline" className={`inline-flex items-center gap-1 text-sm ${LINK}`}>
          Full timeline
          <ArrowRight aria-hidden="true" className="h-3.5 w-3.5" />
        </Link>
      }
    >
      {state.status === "loading" && (
        <p role="status" className="text-sm text-stone-500">
          Loading recent activity…
        </p>
      )}

      {state.status === "error" && (
        <div className="text-sm text-stone-600">
          <p>
            <span className="font-medium text-stone-800">{describeApiError(state.error).title}.</span>{" "}
            Recent activity could not be loaded.
          </p>
          <button type="button" onClick={retry} className={`mt-2 text-sm ${LINK}`}>
            Try again
          </button>
        </div>
      )}

      {state.status === "ready" && state.events.length === 0 && (
        <EmptyState icon={<History />} title="Nothing recorded yet">
          New documents, consultations and measurements will appear here.
        </EmptyState>
      )}

      {state.status === "ready" && state.events.length > 0 && (
        <ol aria-label="Recent activity" className="divide-y divide-stone-100">
          {state.events.slice(0, limit).map((event) => (
            <li key={event.id} className="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
              <EventNode eventType={event.event_type} status={event.verification_status} size="sm" />
              <div className="min-w-0 flex-1">
                <p className="text-[15px] font-medium leading-snug text-stone-900">{event.title}</p>
                <p className="mt-0.5 text-xs text-stone-500">
                  <time dateTime={event.event_time}>
                    {formatDayHeading(event.event_time)}, {formatTime(event.event_time)}
                  </time>
                  {" · "}
                  {eventTypeLabel(event.event_type)}
                </p>
              </div>
              <div className="hidden shrink-0 sm:block">
                <ProvenanceBadge status={event.verification_status} />
              </div>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}
