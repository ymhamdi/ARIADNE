"use client";

import React, { useState } from "react";
import {
  CalendarClock,
  CircleCheck,
  CircleDashed,
  ClipboardList,
  FlaskConical,
  CircleHelp,
  ListChecks,
  Pill,
  ScanLine,
  Send,
  Stethoscope,
  type LucideIcon,
} from "lucide-react";
import { Alert, Button } from "@/components/ui";
import { describeApiError } from "@/features/patient-dashboard/errors";
import { Tag } from "@/features/patient-dashboard/components/workspace/primitives";
import { FOCUS } from "@/features/patient-dashboard/components/workspace/tokens";
import {
  dueLabel,
  formatShortDate,
  sourceTag,
  TASK_STATUS_LABELS,
  TASK_TYPE_LABELS,
} from "@/features/patient-dashboard/care/format";
import type {
  CareTaskDTO,
  CareTaskPatientUpdate,
  CareTaskStatus,
  CareTaskType,
} from "@/features/patient-dashboard/care/types";

const TYPE_ICONS: Record<CareTaskType, LucideIcon> = {
  follow_up_visit: Stethoscope,
  lab_test: FlaskConical,
  imaging: ScanLine,
  medication_review: Pill,
  referral_follow_up: Send,
  patient_education: ClipboardList,
  other: ListChecks,
};

const STATUS_STYLE: Record<CareTaskStatus, { icon: LucideIcon; className: string }> = {
  pending: { icon: CircleDashed, className: "border-stone-200 bg-white text-stone-700" },
  in_progress: { icon: CalendarClock, className: "border-sky-200 bg-sky-50 text-sky-800" },
  completed: { icon: CircleCheck, className: "border-brand-100 bg-brand-50 text-brand-700" },
  status_unknown: { icon: CircleHelp, className: "border-amber-200 bg-amber-50 text-amber-900" },
  cancelled: { icon: CircleDashed, className: "border-stone-200 bg-stone-50 text-stone-500" },
};

export function TaskStatusPill({ status }: { status: CareTaskStatus }) {
  const style = STATUS_STYLE[status];
  const Icon = style.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-medium ${style.className}`}
    >
      <Icon aria-hidden="true" className="h-3.5 w-3.5" strokeWidth={2} />
      {TASK_STATUS_LABELS[status]}
    </span>
  );
}

export interface CareTaskItemProps {
  task: CareTaskDTO;
  /** Resolves with the updated task; rejects with an API error. Omit for a read-only item. */
  onUpdate?: (taskId: string, body: CareTaskPatientUpdate) => Promise<unknown>;
  now?: Date;
}

type Mode = "idle" | "confirm_done";

/** One care task. The patient can report progress; only the care team can change anything else. */
export function CareTaskItem({ task, onUpdate, now }: CareTaskItemProps) {
  const [mode, setMode] = useState<Mode>("idle");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const titleId = `task-${task.id}`;
  const noteId = `task-note-${task.id}`;
  const Icon = TYPE_ICONS[task.task_type] ?? ListChecks;
  const tag = sourceTag(task.source_module);
  const open = task.status === "pending" || task.status === "in_progress" || task.status === "status_unknown";
  const unknown = task.status === "status_unknown";
  const finished = !open;

  async function submit(body: CareTaskPatientUpdate) {
    if (!onUpdate) return;
    setBusy(true);
    setError(null);
    try {
      await onUpdate(task.id, body);
      setMode("idle");
      setNote("");
    } catch (err) {
      const view = describeApiError(err);
      setError(`${view.title}: ${view.message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article
      aria-labelledby={titleId}
      className={`rounded-xl border px-4 py-4 shadow-[0_1px_2px_rgba(41,37,36,0.04)] sm:px-5 ${
        unknown ? "border-amber-200 bg-[#FCF6E8]" : finished ? "border-stone-200/70 bg-stone-50/70" : "border-stone-200/80 bg-white"
      }`}
    >
      <div className="flex gap-3 sm:gap-4">
        <span
          aria-hidden="true"
          className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${
            finished ? "bg-stone-100 text-stone-400" : "bg-brand-50 text-brand-700"
          }`}
        >
          <Icon className="h-[18px] w-[18px]" strokeWidth={1.75} />
        </span>
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-col gap-1.5 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
            <div className="min-w-0">
              <p className="text-xs text-stone-500">
                {TASK_TYPE_LABELS[task.task_type]}
                {task.due_at && !finished && (
                  <>
                    {" · "}
                    <time dateTime={task.due_at} className="font-medium text-stone-700">
                      {dueLabel(task, now)}
                    </time>
                  </>
                )}
                {task.status === "completed" && task.completed_at && ` · Done ${formatShortDate(task.completed_at)}`}
              </p>
              <h3
                id={titleId}
                className={`text-[15px] font-medium leading-snug ${finished ? "text-stone-500" : "text-stone-900"} ${
                  task.status === "cancelled" ? "line-through decoration-stone-300" : ""
                }`}
              >
                {task.title}
              </h3>
            </div>
            <div className="shrink-0">
              <TaskStatusPill status={task.status} />
            </div>
          </div>

          {task.description && <p className="text-sm leading-relaxed text-stone-600">{task.description}</p>}

          {unknown && (
            <p className="text-sm leading-relaxed text-amber-950/80">
              The due date has passed and we don&apos;t know yet whether this happened. If it is done,
              let your care team know here. If not, they will follow up with you.
            </p>
          )}

          {task.status_note && (
            <p className="text-xs text-stone-500">
              Note: <span className="text-stone-700">{task.status_note}</span>
            </p>
          )}

          {(tag || task.condition_case_id) && (
            <div className="flex flex-wrap gap-2 pt-0.5">
              {tag ? (
                <Tag tone={tag.tone}>{tag.label}</Tag>
              ) : (
                <Tag tone="teal">Linked to a condition follow-up</Tag>
              )}
            </div>
          )}

          {error && (
            <Alert tone="warning" className="mt-2">
              {error}
            </Alert>
          )}

          {onUpdate && open && mode === "idle" && (
            <div className="flex flex-wrap gap-2 pt-2">
              <Button size="sm" disabled={busy} onClick={() => setMode("confirm_done")}>
                Mark as done
              </Button>
              {task.status !== "in_progress" && (
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={busy}
                  onClick={() => void submit({ status: "in_progress" })}
                >
                  I&apos;ve started
                </Button>
              )}
            </div>
          )}

          {onUpdate && open && mode === "confirm_done" && (
            <div
              role="group"
              aria-label="Confirm this task is done"
              className="mt-2 space-y-3 rounded-lg border border-stone-200 bg-white p-3.5"
            >
              <p className="text-sm text-stone-700">
                Mark &ldquo;{task.title}&rdquo; as done? Your care team will see it. This cannot be
                undone here.
              </p>
              <div>
                <label htmlFor={noteId} className="mb-1 block text-xs font-medium text-stone-600">
                  Note for your care team (optional)
                </label>
                <textarea
                  id={noteId}
                  rows={2}
                  maxLength={500}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  className={`w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-brand-600 ${FOCUS}`}
                />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  disabled={busy}
                  onClick={() =>
                    void submit({ status: "completed", ...(note.trim() ? { status_note: note.trim() } : {}) })
                  }
                >
                  {busy ? "Saving…" : "Yes, it's done"}
                </Button>
                <Button size="sm" variant="ghost" disabled={busy} onClick={() => setMode("idle")}>
                  Cancel
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>
    </article>
  );
}
