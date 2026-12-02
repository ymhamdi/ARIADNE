"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Alert, Badge, Button, Card } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { CoordinationApi } from "@/features/care-coordination/api";
import type { CarePlanDTO, CarePlanStatus } from "@/features/care-coordination/types";

const STATUS: Record<CarePlanStatus, { label: string; tone: "success" | "info" | "neutral" }> = {
  active: { label: "Active", tone: "success" },
  on_hold: { label: "On hold", tone: "info" },
  completed: { label: "Completed", tone: "neutral" },
  cancelled: { label: "Cancelled", tone: "neutral" },
};
const FIELD = "mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm";

export interface ConditionCaseOption {
  id: string;
  label: string;
}

export interface CarePlanPanelProps {
  patientId: string;
  api: CoordinationApi;
  /** Only clinicians author plans; other viewers get the read-only list. */
  canCreate: boolean;
  conditionCases?: ConditionCaseOption[];
  onChanged?: (plans: CarePlanDTO[]) => void;
  now?: () => Date;
}

export function CarePlanPanel({
  patientId,
  api,
  canCreate,
  conditionCases = [],
  onChanged,
  now = () => new Date(),
}: CarePlanPanelProps) {
  const [plans, setPlans] = useState<CarePlanDTO[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [goal, setGoal] = useState("");
  const [reviewDate, setReviewDate] = useState("");
  const [caseId, setCaseId] = useState("");
  const [result, setResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  // Kept in a ref so an inline callback from the parent never re-triggers loading.
  const onChangedRef = useRef(onChanged);
  useEffect(() => {
    onChangedRef.current = onChanged;
  });

  const load = useCallback(async () => {
    try {
      const list = await api.listCarePlans(patientId);
      setPlans(list);
      onChangedRef.current?.(list);
    } catch (err) {
      setLoadError(err instanceof WaselCareApiError ? err.message : "Care plans could not be loaded.");
    }
  }, [api, patientId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setResult(null);
    const problems: string[] = [];
    if (title.trim().length < 2) problems.push("Give the plan a title.");
    if (goal.trim().length < 2) problems.push("Describe the goal of the plan.");
    if (reviewDate && reviewDate < now().toISOString().slice(0, 10)) {
      problems.push("The review date cannot be in the past.");
    }
    if (problems.length) {
      setResult({ tone: "danger", text: problems.join(" ") });
      return;
    }
    setSaving(true);
    try {
      const plan = await api.createCarePlan(patientId, {
        title: title.trim(),
        goal_summary: goal.trim(),
        review_date: reviewDate || null,
        condition_case_id: caseId || null,
      });
      setTitle("");
      setGoal("");
      setReviewDate("");
      setCaseId("");
      setResult({ tone: "success", text: `Care plan "${plan.title}" created.` });
      await load();
    } catch (err) {
      setResult({
        tone: "danger",
        text: err instanceof WaselCareApiError ? err.message : "The care plan could not be saved.",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card title="Care plans" subtitle="Goals agreed with the patient; tasks can be attached to a plan.">
      {loadError && <Alert tone="danger">{loadError}</Alert>}
      {!loadError && plans === null && <p className="text-sm text-slate-500">Loading care plans…</p>}
      {plans && plans.length === 0 && <p className="text-sm text-slate-500">No care plan yet.</p>}
      {plans && plans.length > 0 && (
        <ul aria-label="Care plans" className="mb-4 space-y-2">
          {plans.map((plan) => (
            <li key={plan.id} className="rounded-lg border border-slate-200 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-semibold text-slate-900">{plan.title}</p>
                <Badge tone={STATUS[plan.status].tone}>{STATUS[plan.status].label}</Badge>
              </div>
              <p className="mt-1 text-sm text-slate-700">{plan.goal_summary}</p>
              <p className="mt-1 text-xs text-slate-500">
                Since {plan.start_date}
                {plan.review_date ? ` · review by ${plan.review_date}` : ""}
              </p>
            </li>
          ))}
        </ul>
      )}

      {canCreate && (
        <form aria-label="New care plan" onSubmit={submit} noValidate className="space-y-3 border-t border-slate-100 pt-3">
          {result && <Alert tone={result.tone}>{result.text}</Alert>}
          <label className="block text-sm text-slate-700">
            Plan title
            <input className={FIELD} maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
          </label>
          <label className="block text-sm text-slate-700">
            Goal
            <textarea
              className={FIELD}
              rows={2}
              maxLength={4000}
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm text-slate-700">
              Review date (optional)
              <input type="date" className={FIELD} value={reviewDate} onChange={(e) => setReviewDate(e.target.value)} />
            </label>
            {conditionCases.length > 0 && (
              <label className="text-sm text-slate-700">
                Linked condition (optional)
                <select className={FIELD} value={caseId} onChange={(e) => setCaseId(e.target.value)}>
                  <option value="">General plan</option>
                  {conditionCases.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <Button type="submit" disabled={saving}>
            {saving ? "Saving…" : "Create care plan"}
          </Button>
        </form>
      )}
    </Card>
  );
}
