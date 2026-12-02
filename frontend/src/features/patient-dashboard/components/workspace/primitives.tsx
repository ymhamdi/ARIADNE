import React from "react";
import { DISPLAY, EYEBROW, SURFACE } from "@/features/patient-dashboard/components/workspace/tokens";

/** Page heading used by every patient workspace screen. */
export function PageHeader({
  eyebrow,
  title,
  description,
  aside,
}: {
  eyebrow?: React.ReactNode;
  title: React.ReactNode;
  description?: React.ReactNode;
  aside?: React.ReactNode;
}) {
  return (
    <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="max-w-2xl space-y-2">
        {eyebrow && <p className={EYEBROW}>{eyebrow}</p>}
        <h1 className={`${DISPLAY} text-[2rem] font-medium leading-[1.1] tracking-[-0.01em] text-stone-900 sm:text-[2.5rem]`}>
          {title}
        </h1>
        {description && <p className="text-[15px] leading-relaxed text-stone-600">{description}</p>}
      </div>
      {aside && <div className="shrink-0">{aside}</div>}
    </header>
  );
}

/**
 * A titled block of the page. Not every block needs a box: `plain` renders the heading and
 * content directly on the canvas with a hairline rule.
 */
export function Panel({
  title,
  eyebrow,
  action,
  children,
  plain = false,
  className = "",
  id,
}: {
  title?: React.ReactNode;
  eyebrow?: React.ReactNode;
  action?: React.ReactNode;
  children: React.ReactNode;
  plain?: boolean;
  className?: string;
  id?: string;
}) {
  const headingId = id ? `${id}-heading` : undefined;
  return (
    <section
      aria-labelledby={headingId}
      className={`${plain ? "" : `${SURFACE} p-5 sm:p-6`} ${className}`}
    >
      {(title || eyebrow || action) && (
        <div className={`mb-4 flex items-start justify-between gap-4 ${plain ? "border-b border-stone-200/80 pb-3" : ""}`}>
          <div className="space-y-1">
            {eyebrow && <p className={EYEBROW}>{eyebrow}</p>}
            {title && (
              <h2 id={headingId} className={`${DISPLAY} text-xl font-medium leading-tight text-stone-900`}>
                {title}
              </h2>
            )}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

/** Honest, compact label shown whenever an adapter serves synthetic data. */
export function DataSourceTag() {
  return (
    <span
      title="This screen uses the MOCK_ADAPTER. Nothing shown comes from a real record."
      className="inline-flex items-center gap-2 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-900"
    >
      <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-amber-500" />
      Synthetic demo data
    </span>
  );
}

export function EmptyState({
  icon,
  title,
  children,
  action,
}: {
  icon: React.ReactNode;
  title: React.ReactNode;
  children?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center rounded-xl border border-dashed border-stone-300 bg-white/60 px-6 py-10 text-center">
      <div aria-hidden="true" className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-stone-100 text-stone-500 [&>svg]:h-5 [&>svg]:w-5">
        {icon}
      </div>
      <p className="text-[15px] font-medium text-stone-800">{title}</p>
      {children && <div className="mt-1 max-w-sm text-sm text-stone-500">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

/** Placeholder bars that keep the page's shape while data loads; the label stays readable. */
export function LoadingBlock({ label, rows = 3 }: { label: string; rows?: number }) {
  return (
    <div className="space-y-3">
      <p role="status" className="sr-only">
        {label}
      </p>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} aria-hidden="true" className={`${SURFACE} animate-pulse p-5`}>
          <div className="h-3 w-24 rounded bg-stone-200/80" />
          <div className="mt-3 h-4 w-2/3 rounded bg-stone-200/70" />
          <div className="mt-2 h-3 w-1/2 rounded bg-stone-100" />
        </div>
      ))}
    </div>
  );
}

/** A small rounded label with a restrained colour role. */
export function Tag({
  children,
  tone = "neutral",
}: {
  children: React.ReactNode;
  tone?: "neutral" | "teal" | "cancer" | "diabetes" | "amber";
}) {
  const tones = {
    neutral: "bg-stone-100 text-stone-700",
    teal: "bg-brand-50 text-brand-700",
    cancer: "bg-[#F2EDF5] text-[#5C3B6F]",
    diabetes: "bg-sky-50 text-sky-800",
    amber: "bg-amber-50 text-amber-900",
  } as const;
  return (
    <span className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}
