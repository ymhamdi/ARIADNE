import React from "react";
import { ProvenanceBadge } from "@/components/ui";
import { PROVENANCE_STYLE, Tag } from "@/features/patient-dashboard";
import { CONDITION_CATEGORIES } from "@/features/timeline/filters";
import {
  CATEGORY_LABELS,
  eventTypeLabel,
  formatTime,
  sourceModuleLabel,
} from "@/features/timeline/format";
import type { TimelineEventDTO } from "@/features/timeline/types";

function ConditionTag({ event }: { event: TimelineEventDTO }) {
  if (event.data_category === "cancer") return <Tag tone="cancer">Cancer follow-up</Tag>;
  if (event.data_category === "diabetes") return <Tag tone="diabetes">Diabetes follow-up</Tag>;
  if (CONDITION_CATEGORIES.includes(event.data_category)) {
    return <Tag tone="teal">{CATEGORY_LABELS[event.data_category]} follow-up</Tag>;
  }
  return (
    <>
      <Tag>{CATEGORY_LABELS[event.data_category]}</Tag>
      {event.condition_case_id && <Tag tone="teal">Linked to a condition follow-up</Tag>}
    </>
  );
}

export function TimelineEventItem({ event }: { event: TimelineEventDTO }) {
  const titleId = `timeline-event-${event.id}`;
  const status = event.verification_status;
  const rejected = status === "rejected";

  return (
    <article
      aria-labelledby={titleId}
      className={`rounded-xl border px-4 py-3.5 shadow-[0_1px_2px_rgba(41,37,36,0.04)] transition-colors sm:px-5 ${PROVENANCE_STYLE[status].surface}`}
    >
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
        <div className="min-w-0 space-y-1">
          <p className="flex flex-wrap items-center gap-x-2 text-xs text-stone-500">
            <time dateTime={event.event_time} className="font-semibold tabular-nums text-stone-700">
              {formatTime(event.event_time)}
            </time>
            <span aria-hidden="true" className="text-stone-300">
              /
            </span>
            <span>{eventTypeLabel(event.event_type)}</span>
          </p>
          <h3
            id={titleId}
            className={`text-[15px] font-medium leading-snug ${rejected ? "text-stone-500" : "text-stone-900"}`}
          >
            {event.title}
          </h3>
          {event.summary_snippet && (
            <p className="text-sm leading-relaxed text-stone-600">{event.summary_snippet}</p>
          )}
          <div className="flex flex-wrap items-center gap-2 pt-1.5">
            <ConditionTag event={event} />
            <span className="text-xs text-stone-500">Source: {sourceModuleLabel(event.source_module)}</span>
          </div>
        </div>
        <div className="shrink-0">
          <ProvenanceBadge status={status} />
        </div>
      </div>
    </article>
  );
}
