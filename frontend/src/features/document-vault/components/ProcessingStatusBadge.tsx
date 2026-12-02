import React from "react";
import {
  CircleAlert,
  CircleCheck,
  Hourglass,
  LoaderCircle,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";
import { JOB_STATUS_META } from "@/features/document-vault/format";
import type { ProcessingJobStatus } from "@/features/document-vault/types";

const STYLE: Record<ProcessingJobStatus, { icon: LucideIcon; className: string; spin?: boolean }> = {
  queued: { icon: Hourglass, className: "border-stone-200 bg-stone-50 text-stone-700" },
  processing: { icon: LoaderCircle, className: "border-sky-200 bg-sky-50 text-sky-800", spin: true },
  completed: { icon: CircleCheck, className: "border-brand-100 bg-brand-50 text-brand-700" },
  failed: { icon: CircleAlert, className: "border-rose-200 bg-rose-50 text-rose-800" },
  needs_manual_review: { icon: TriangleAlert, className: "border-amber-200 bg-amber-50 text-amber-900" },
};

/** Processing state of an uploaded document. The text label carries the meaning; the icon repeats it. */
export function ProcessingStatusBadge({ status }: { status: ProcessingJobStatus }) {
  const meta = JOB_STATUS_META[status];
  const style = STYLE[status];
  const Icon = style.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-medium ${style.className}`}
    >
      <Icon
        aria-hidden="true"
        strokeWidth={2}
        className={`h-3.5 w-3.5 ${style.spin ? "motion-safe:animate-spin" : ""}`}
      />
      {meta.label}
    </span>
  );
}
