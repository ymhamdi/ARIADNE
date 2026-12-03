import React from "react";
import { FOCUS } from "@/features/patient-dashboard";
import { TIMELINE_FILTERS } from "@/features/timeline/filters";
import type { TimelineFilter } from "@/features/timeline/types";

export interface TimelineFilterChipsProps {
  value: TimelineFilter;
  onChange: (filter: TimelineFilter) => void;
}

const DOTS: Record<TimelineFilter, string | null> = {
  all: null,
  core: "bg-stone-400",
  cancer: "bg-[#8A5BA3]",
  diabetes: "bg-sky-500",
};

/** Segmented control: one selection at a time, toggle buttons for screen readers. */
export function TimelineFilterChips({ value, onChange }: TimelineFilterChipsProps) {
  return (
    <div
      role="group"
      aria-label="Filter timeline"
      className="inline-flex max-w-full overflow-x-auto rounded-lg border border-stone-200/80 bg-stone-100/80 p-1"
    >
      {TIMELINE_FILTERS.map((option) => {
        const active = option.id === value;
        const dot = DOTS[option.id];
        return (
          <button
            key={option.id}
            type="button"
            aria-pressed={active}
            onClick={() => {
              if (!active) onChange(option.id);
            }}
            className={`inline-flex items-center gap-2 whitespace-nowrap rounded-md px-3.5 py-1.5 text-sm font-medium transition-colors duration-150 ${FOCUS} ${
              active
                ? "bg-white text-stone-900 shadow-[0_1px_2px_rgba(41,37,36,0.08)]"
                : "text-stone-500 hover:text-stone-800"
            }`}
          >
            {dot && <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${dot}`} />}
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
