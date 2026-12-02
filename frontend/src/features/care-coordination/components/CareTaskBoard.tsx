"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Alert, Badge, Button, Card } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import { localInputToIso, type CoordinationApi } from "@/features/care-coordination/api";
import {
  SOURCE_LABELS,
  TASK_TYPE_LABELS,
  formatDateTime,
} from "@/features/care-coordination/components/format";
import { TaskStatusBadge } from "@/features/care-coordination/components/TaskStatusBadge";
import type {
  CareTaskDTO,
  CareTaskStatus,
  CareTaskUpdate,
  CoordinationViewer,
} from "@/features/care-coordination/types";

export interface CareTaskBoardProps {
  patientId: string;
  viewer: CoordinationViewer;
  api: CoordinationApi;
  /** Caregivers only get progress buttons when their grant includes `manage_care_tasks`. */
  canManage?: boolean;
  /** Bump to reload after the parent created a task. */
  refreshKey?: number;
  title?: string;
}

const OPEN: CareTaskStatus[] = ["pending", "in_progress"];
const CLOSED: CareTaskStatus[] = ["completed", "cancelled"];

function errorMessage(err: unknown): string {
  if (err instanceof WaselCareApiError) {
    if (err.status === 403) return `Not allowed: ${err.message}`;
    return err.message;
  }
  return "Something went wrong. Please try again.";
}

function byDue(a: CareTaskDTO, b: CareTaskDTO): number {
  if (!a.due_at) return b.due_at ? 1 : 0;
  if (!b.due_at) return -1;
  return new Date(a.due_at).getTime() - new Date(b.due_at).getTime();
}

export function CareTaskBoard({
  patientId,
  viewer,
  api,
  canManage = viewer !== "caregiver",
  refreshKey = 0,
  title = "Care tasks",
}: CareTaskBoardProps) {
  const [tasks, setTasks] = useState<CareTaskDTO[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      setTasks(await api.listTasks(patientId));
    } catch (err) {
      setTasks(null);
      setLoadError(errorMessage(err));
    }
  }, [api, patientId]);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  async function update(task: CareTaskDTO, body: CareTaskUpdate, done: string) {
    setBusyId(task.id);
    setNotice(null);
    try {
      const updated = await api.updateTask(task.id, body);
      setTasks((current) => current?.map((t) => (t.id === updated.id ? updated : t)) ?? null);
      setNotice({ tone: "success", text: done });
    } catch (err) {
      setNotice({ tone: "danger", text: errorMessage(err) });
    } finally {
      setBusyId(null);
    }
  }

  if (loadError) {
    return (
      <Card title={title}>
        <Alert tone="danger" title="Care tasks could not be loaded">
          {loadError}
        </Alert>
      </Card>
    );
  }
  if (tasks === null) {
    return (
      <Card title={title}>
        <p className="text-sm text-slate-500" aria-live="polite">
          Loading care tasks…
        </p>
      </Card>
    );
  }

  const unknown = tasks.filter((t) => t.status === "status_unknown").sort(byDue);
  const open = tasks.filter((t) => OPEN.includes(t.status)).sort(byDue);
  const closed = tasks.filter((t) => CLOSED.includes(t.status));
  const actionsAllowed = viewer === "clinician" || canManage;

  return (
    <Card
      title={title}
      subtitle={`${open.length + unknown.length} open · ${closed.length} closed`}
      action={api.isMock ? <Badge tone="warning">Synthetic demo data</Badge> : undefined}
    >
      {notice && (
        <Alert tone={notice.tone} className="mb-4">
          {notice.text}
        </Alert>
      )}

      {unknown.length > 0 && (
        <section aria-labelledby="tasks-unknown" className="mb-5">
          <h3 id="tasks-unknown" className="mb-1 text-sm font-semibold text-amber-900">
            Needs confirmation
          </h3>
          <p className="mb-2 text-xs text-slate-600">
            The due date passed and nobody recorded an outcome. This does not mean the step was
            missed — please confirm what happened.
          </p>
          <ul aria-label="Tasks needing confirmation" className="space-y-2">
            {unknown.map((task) => (
              <TaskRow
                key={task.id}
                task={task}
                viewer={viewer}
                actionsAllowed={actionsAllowed}
                busy={busyId === task.id}
                onUpdate={update}
              />
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="tasks-open" className="mb-5">
        <h3 id="tasks-open" className="mb-2 text-sm font-semibold text-slate-800">
          Open
        </h3>
        {open.length === 0 ? (
          <p className="text-sm text-slate-500">No open care tasks.</p>
        ) : (
          <ul aria-label="Open tasks" className="space-y-2">
            {open.map((task) => (
              <TaskRow
                key={task.id}
                task={task}
                viewer={viewer}
                actionsAllowed={actionsAllowed}
                busy={busyId === task.id}
                onUpdate={update}
              />
            ))}
          </ul>
        )}
      </section>

      {closed.length > 0 && (
        <details>
          <summary className="cursor-pointer text-sm font-semibold text-slate-700">
            Closed ({closed.length})
          </summary>
          <ul aria-label="Closed tasks" className="mt-2 space-y-2">
            {closed.map((task) => (
              <TaskRow
                key={task.id}
                task={task}
                viewer={viewer}
                actionsAllowed={false}
                busy={false}
                onUpdate={update}
              />
            ))}
          </ul>
        </details>
      )}
    </Card>
  );
}

interface TaskRowProps {
  task: CareTaskDTO;
  viewer: CoordinationViewer;
  actionsAllowed: boolean;
  busy: boolean;
  onUpdate: (task: CareTaskDTO, body: CareTaskUpdate, done: string) => Promise<void>;
}

function TaskRow({ task, viewer, actionsAllowed, busy, onUpdate }: TaskRowProps) {
  const [newDue, setNewDue] = useState("");
  const source = SOURCE_LABELS[task.source_module];
  const isClinician = viewer === "clinician";
  const isUnknown = task.status === "status_unknown";

  return (
    <li className="rounded-lg border border-slate-200 p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-sm font-medium text-slate-900">{task.title}</p>
          <p className="mt-0.5 text-xs text-slate-500">
            {TASK_TYPE_LABELS[task.task_type]} · Due {formatDateTime(task.due_at)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1">
          {source && <Badge tone="neutral">{source}</Badge>}
          <TaskStatusBadge status={task.status} />
        </div>
      </div>
      {task.description && <p className="mt-2 text-sm text-slate-700">{task.description}</p>}
      {task.status_note && <p className="mt-2 text-xs italic text-slate-600">{task.status_note}</p>}

      {actionsAllowed && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {task.status === "pending" && (
            <Button
              size="sm"
              variant="secondary"
              disabled={busy}
              onClick={() => onUpdate(task, { status: "in_progress" }, "Marked as in progress.")}
            >
              Start
            </Button>
          )}
          <Button
            size="sm"
            disabled={busy}
            onClick={() =>
              onUpdate(
                task,
                { status: "completed" },
                isUnknown ? "Confirmed as done." : "Marked as done.",
              )
            }
          >
            {isUnknown ? "Confirm it was done" : "Mark done"}
          </Button>
          {isClinician && (
            <Button
              size="sm"
              variant="ghost"
              disabled={busy}
              onClick={() => onUpdate(task, { status: "cancelled" }, "Task cancelled.")}
            >
              Cancel task
            </Button>
          )}
          {isClinician && isUnknown && (
            <form
              className="flex items-center gap-2"
              onSubmit={(event) => {
                event.preventDefault();
                const iso = localInputToIso(newDue);
                if (iso) void onUpdate(task, { due_at: iso }, "Task re-opened with a new date.");
              }}
            >
              <label className="text-xs text-slate-600" htmlFor={`due-${task.id}`}>
                New due date
              </label>
              <input
                id={`due-${task.id}`}
                type="datetime-local"
                className="rounded-md border border-slate-300 px-2 py-1 text-xs"
                value={newDue}
                onChange={(event) => setNewDue(event.target.value)}
              />
              <Button size="sm" variant="secondary" type="submit" disabled={busy || !newDue}>
                Re-open
              </Button>
            </form>
          )}
        </div>
      )}
    </li>
  );
}
