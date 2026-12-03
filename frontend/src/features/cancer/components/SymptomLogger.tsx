"use client";

import React, { useId, useState } from "react";
import { Alert, Badge, Button, ProvenanceBadge } from "@/components/ui";
import {
  REPORTER_LABEL,
  SEVERITY_LABEL,
  formatDateTime,
} from "@/features/cancer/components/format";
import {
  SEVERITY_GRADES,
  type CancerSymptomReportCreate,
  type CancerSymptomReportDTO,
  type SeverityGrade,
} from "@/features/cancer/types";
import { WaselCareApiError } from "@/lib/api-client/client";

interface SymptomLoggerProps {
  symptoms: CancerSymptomReportDTO[];
  /** UI hint only — the backend enforces who may record symptoms. */
  canLog: boolean;
  formTitle: string;
  onSubmit: (body: CancerSymptomReportCreate) => Promise<void>;
}

function submitErrorMessage(err: unknown): string {
  if (err instanceof WaselCareApiError && err.status === 403) {
    return "You are not permitted to log side effects for this patient.";
  }
  if (err instanceof WaselCareApiError && err.status === 422) {
    return "Some details were not accepted. Check the side effect name and severity grade.";
  }
  return "The side effect could not be saved. Please try again.";
}

export function SymptomLogger({ symptoms, canLog, formTitle, onSubmit }: SymptomLoggerProps) {
  const ids = useId();
  const [name, setName] = useState("");
  const [grade, setGrade] = useState<SeverityGrade | "">("");
  const [onset, setOnset] = useState("");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaved(false);
    if (!name.trim() || grade === "") {
      setError("Enter the side effect and choose a severity grade from 1 to 5.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      await onSubmit({
        symptom_name: name.trim(),
        severity_grade: grade,
        onset_at: onset ? new Date(onset).toISOString() : null,
        patient_note: note.trim() || null,
      });
      setName("");
      setGrade("");
      setOnset("");
      setNote("");
      setSaved(true);
    } catch (err) {
      setError(submitErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="cancer-symptoms-heading" className="space-y-3">
      <h3 id="cancer-symptoms-heading" className="text-sm font-semibold text-slate-900">
        Side effects
      </h3>

      {canLog && (
        <form
          aria-label={formTitle}
          onSubmit={handleSubmit}
          noValidate
          className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4"
        >
          <p className="text-sm font-medium text-slate-900">{formTitle}</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <label htmlFor={`${ids}-name`} className="text-sm text-slate-700">
              Side effect
              <input
                id={`${ids}-name`}
                value={name}
                maxLength={120}
                onChange={(e) => setName(e.target.value)}
                className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                placeholder="e.g. Fatigue"
              />
            </label>
            <label htmlFor={`${ids}-grade`} className="text-sm text-slate-700">
              Severity grade
              <select
                id={`${ids}-grade`}
                value={grade}
                onChange={(e) => setGrade(e.target.value ? (Number(e.target.value) as SeverityGrade) : "")}
                className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value="">Choose 1–5</option>
                {SEVERITY_GRADES.map((g) => (
                  <option key={g} value={g}>
                    {SEVERITY_LABEL[g]}
                  </option>
                ))}
              </select>
            </label>
            <label htmlFor={`${ids}-onset`} className="text-sm text-slate-700">
              Started (optional)
              <input
                id={`${ids}-onset`}
                type="datetime-local"
                value={onset}
                onChange={(e) => setOnset(e.target.value)}
                className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </label>
            <label htmlFor={`${ids}-note`} className="text-sm text-slate-700">
              Note (optional)
              <input
                id={`${ids}-note`}
                value={note}
                maxLength={2000}
                onChange={(e) => setNote(e.target.value)}
                className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </label>
          </div>
          <p className="text-xs text-slate-500">
            Logged side effects are shared with your care team but are not reviewed automatically.
            For urgent symptoms, contact your oncology team or emergency services.
          </p>
          {error && <Alert tone="danger">{error}</Alert>}
          {saved && (
            <p role="status" className="text-sm text-emerald-700">
              Side effect logged.
            </p>
          )}
          <Button type="submit" size="sm" disabled={submitting}>
            {submitting ? "Saving…" : "Log side effect"}
          </Button>
        </form>
      )}

      {symptoms.length === 0 ? (
        <p className="text-sm text-slate-600">No side effects logged yet.</p>
      ) : (
        <ul aria-label="Logged side effects" className="divide-y divide-slate-100 rounded-lg border border-slate-200">
          {symptoms.map((symptom) => (
            <li key={symptom.id} className="flex flex-wrap items-start justify-between gap-2 p-3">
              <div>
                <p className="text-sm font-medium text-slate-900">{symptom.symptom_name}</p>
                <p className="text-xs text-slate-500">
                  {REPORTER_LABEL[symptom.recorded_by_role] ?? "Recorded"} ·{" "}
                  {formatDateTime(symptom.onset_at ?? symptom.created_at)}
                </p>
                {symptom.patient_note && <p className="mt-1 text-sm text-slate-600">{symptom.patient_note}</p>}
              </div>
              <div className="flex flex-wrap gap-2">
                <Badge tone="neutral">Grade {symptom.severity_grade}</Badge>
                <ProvenanceBadge status={symptom.verification_status} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
