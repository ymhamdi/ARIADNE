import React from "react";
import { ProvenanceBadge } from "@/components/ui";
import type { VerificationStatus } from "@/lib/types/contracts";

/**
 * The records an AI draft was built from, so a reviewer reads them before approving.
 * Model output is loosely typed, so anything that is not a known field is left out, not guessed.
 */

type Item = Record<string, unknown>;

const VERIFICATION: readonly string[] = [
  "self_reported",
  "ai_extracted",
  "patient_confirmed",
  "clinician_verified",
  "rejected",
];

function text(value: unknown): string | null {
  if (typeof value === "string" && value.trim()) return value.trim();
  return typeof value === "number" ? String(value) : null;
}

function object(value: unknown): Item {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? (value as Item) : {};
}

function join(parts: unknown[], separator = " · "): string | null {
  return parts.map(text).filter(Boolean).join(separator) || null;
}

function humanize(value: unknown): string | null {
  const raw = text(value);
  return raw ? raw.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase()) : null;
}

function describeCondition(item: Item): string | null {
  const profile = object(item.profile);
  const name = text(profile.diagnosis_label) ?? humanize(profile.diabetes_type);
  const hba1c = text(object(item.latest_hba1c).value_percent);
  const area = item.module_type === "cancer" ? "Oncology" : humanize(item.module_type);
  return join([
    join([area, name], ": "),
    profile.stage_summary,
    hba1c && `Latest HbA1c ${hba1c}%`,
  ]);
}

const TASK_STATUS: Record<string, string> = {
  status_unknown: "status unknown, needs confirmation",
  in_progress: "in progress",
  pending: "pending",
};

function describeTask(item: Item): string | null {
  const status = text(item.status);
  const due = text(item.due_at);
  return join([
    item.title,
    due && `due ${due.slice(0, 10)}`,
    status && (TASK_STATUS[status] ?? status.replace(/_/g, " ")),
  ]);
}

const SECTIONS: {
  title: string;
  keys: readonly string[];
  describe: (item: Item) => string | null;
}[] = [
  {
    title: "Allergies",
    keys: ["allergies", "allergies_summary"],
    describe: (a) =>
      join([a.substance, a.reaction, a.severity === "unknown" ? "severity not recorded" : a.severity]),
  },
  {
    title: "Active medications",
    keys: ["medications", "medications_summary"],
    describe: (m) => join([join([m.drug_name, m.dose_text], " "), m.frequency]),
  },
  {
    title: "Conditions",
    keys: ["active_conditions", "active_conditions_summary"],
    describe: describeCondition,
  },
  {
    title: "Open follow-ups",
    keys: ["open_follow_ups", "pending_followups"],
    describe: describeTask,
  },
];

export function DraftContent({ output }: { output: Record<string, unknown> }) {
  return (
    <dl className="grid gap-3 sm:grid-cols-2">
      {SECTIONS.map(({ title, keys, describe }) => {
        const raw = keys.map((k) => output[k]).find(Array.isArray) as unknown[] | undefined;
        if (!raw) return null;
        const rows = raw
          .map((entry) => ({
            label: text(entry) ?? describe(object(entry)),
            verification: text(object(entry).verification_status),
          }))
          .filter((row) => row.label);
        return (
          <div key={title} className="rounded-md border border-slate-200 bg-white p-3">
            <dt className="text-xs font-semibold text-slate-700">{title}</dt>
            <dd className="mt-1 text-sm text-slate-800">
              {rows.length === 0 ? (
                <span className="text-slate-500">None in the records you can see.</span>
              ) : (
                <ul aria-label={title} className="space-y-1">
                  {rows.map((row, i) => (
                    <li key={i} className="flex flex-wrap items-center justify-between gap-2">
                      <span>{row.label}</span>
                      {row.verification && VERIFICATION.includes(row.verification) && (
                        <ProvenanceBadge status={row.verification as VerificationStatus} />
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}
