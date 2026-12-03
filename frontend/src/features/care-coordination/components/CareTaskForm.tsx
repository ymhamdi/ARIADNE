"use client";

import React, { useState } from "react";
import { Alert, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import { dueDateToIso, type CoordinationApi } from "@/features/care-coordination/api";
import { TASK_TYPE_LABELS } from "@/features/care-coordination/components/format";
import type {
  CarePlanDTO,
  CareTaskDTO,
  CareTaskType,
} from "@/features/care-coordination/types";

export interface CareTaskFormProps {
  patientId: string;
  api: CoordinationApi;
  carePlans?: CarePlanDTO[];
  /** Default assignee (usually the patient's user id). */
  assignToUserId?: string | null;
  onCreated?: (task: CareTaskDTO) => void;
  now?: () => Date;
}

const FIELD = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm";
const LABEL = "mb-1 block text-sm font-medium text-slate-700";

export function CareTaskForm({
  patientId,
  api,
  carePlans = [],
  assignToUserId = null,
  onCreated,
  now = () => new Date(),
}: CareTaskFormProps) {
  const [title, setTitle] = useState("");
  const [taskType, setTaskType] = useState<CareTaskType>("follow_up_visit");
  const [due, setDue] = useState("");
  const [description, setDescription] = useState("");
  const [planId, setPlanId] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [status, setStatus] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function validate(form: HTMLFormElement): string[] {
    const problems: string[] = [];
    if (title.trim().length < 2) problems.push("Give the task a title (at least 2 characters).");
    const dueIso = dueDateToIso(due);
    // A half-typed date reaches React as an empty value; only the browser knows something is there.
    if ((due && !dueIso) || !form.checkValidity()) problems.push("The due date is not complete.");
    if (dueIso && new Date(dueIso).getTime() <= now().getTime()) {
      problems.push("The due date must be in the future.");
    }
    return problems;
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setStatus(null);
    const problems = validate(event.currentTarget);
    setErrors(problems);
    if (problems.length > 0) return;

    setSubmitting(true);
    try {
      const task = await api.createTask(patientId, {
        title: title.trim(),
        task_type: taskType,
        due_at: dueDateToIso(due),
        description: description.trim() || null,
        care_plan_id: planId || null,
        assigned_to_user_id: assignToUserId,
      });
      setTitle("");
      setDue("");
      setDescription("");
      setStatus({ tone: "success", text: `Task "${task.title}" added.` });
      onCreated?.(task);
    } catch (err) {
      const text = err instanceof WaselCareApiError ? err.message : "The task could not be saved.";
      setStatus({ tone: "danger", text });
    } finally {
      setSubmitting(false);
    }
  }

  const activePlans = carePlans.filter((p) => p.status === "active");

  return (
    <form aria-label="New care task" onSubmit={submit} noValidate className="space-y-3">
      {errors.length > 0 && (
        <Alert tone="danger" title="Please fix the following">
          <ul className="list-disc pl-4">
            {errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        </Alert>
      )}
      {status && <Alert tone={status.tone}>{status.text}</Alert>}

      <div>
        <label className={LABEL} htmlFor="task-title">
          Task
        </label>
        <input
          id="task-title"
          className={FIELD}
          value={title}
          maxLength={200}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Repeat blood test before next visit"
        />
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className={LABEL} htmlFor="task-type">
            Type
          </label>
          <select
            id="task-type"
            className={FIELD}
            value={taskType}
            onChange={(e) => setTaskType(e.target.value as CareTaskType)}
          >
            {(Object.keys(TASK_TYPE_LABELS) as CareTaskType[]).map((type) => (
              <option key={type} value={type}>
                {TASK_TYPE_LABELS[type]}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className={LABEL} htmlFor="task-due">
            Due date (optional)
          </label>
          <input
            id="task-due"
            type="date"
            className={FIELD}
            value={due}
            onChange={(e) => setDue(e.target.value)}
          />
        </div>
      </div>
      {activePlans.length > 0 && (
        <div>
          <label className={LABEL} htmlFor="task-plan">
            Care plan (optional)
          </label>
          <select
            id="task-plan"
            className={FIELD}
            value={planId}
            onChange={(e) => setPlanId(e.target.value)}
          >
            <option value="">No plan</option>
            {activePlans.map((plan) => (
              <option key={plan.id} value={plan.id}>
                {plan.title}
              </option>
            ))}
          </select>
        </div>
      )}
      <div>
        <label className={LABEL} htmlFor="task-description">
          Instructions for the patient (optional)
        </label>
        <textarea
          id="task-description"
          className={FIELD}
          rows={2}
          maxLength={4000}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </div>
      <Button type="submit" disabled={submitting}>
        {submitting ? "Saving…" : "Add care task"}
      </Button>
    </form>
  );
}
