import React, { useState } from "react";
import { Alert, Button, ProvenanceBadge } from "@/components/ui";
import type {
  GlucoseContext,
  GlucoseReadingCreate,
  GlucoseReadingDTO,
  GlucoseUnit,
} from "@/features/diabetes/types";

interface GlucoseLoggerProps {
  readings: GlucoseReadingDTO[];
  canLog: boolean;
  formTitle: string;
  onSubmit: (payload: GlucoseReadingCreate) => Promise<void>;
}

const CONTEXT_LABELS: Record<GlucoseContext, string> = {
  fasting: "Fasting",
  pre_meal: "Pre-meal",
  post_meal: "Post-meal",
  bedtime: "Bedtime",
  random: "Random",
};

export function GlucoseLogger({ readings, canLog, formTitle, onSubmit }: GlucoseLoggerProps) {
  const [valueInput, setValueInput] = useState("");
  const [unit, setUnit] = useState<GlucoseUnit>("mg/dL");
  const [context, setContext] = useState<GlucoseContext>("fasting");
  const [sourceDevice, setSourceDevice] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const numeric = Number(valueInput);
    if (!Number.isFinite(numeric) || numeric <= 0) {
      setError("Please enter a positive glucose measurement greater than 0.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      await onSubmit({
        value: numeric,
        unit,
        context,
        source_device: sourceDevice.trim() || null,
      });
      setValueInput("");
      setSourceDevice("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save glucose reading.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      {canLog && (
        <form
          onSubmit={handleSubmit}
          noValidate
          className="space-y-3 rounded-lg border border-slate-200 bg-white p-4"
        >
          <h3 className="text-sm font-semibold text-slate-900">{formTitle}</h3>
          {error && <Alert tone="danger">{error}</Alert>}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div>
              <label htmlFor="glucose-value" className="block text-xs font-medium text-slate-700">
                Glucose value
              </label>
              <input
                id="glucose-value"
                type="number"
                step="0.1"
                min="0.1"
                value={valueInput}
                onChange={(e) => setValueInput(e.target.value)}
                placeholder={unit === "mg/dL" ? "e.g. 112" : "e.g. 6.2"}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label htmlFor="glucose-unit" className="block text-xs font-medium text-slate-700">
                Unit
              </label>
              <select
                id="glucose-unit"
                value={unit}
                onChange={(e) => setUnit(e.target.value as GlucoseUnit)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value="mg/dL">mg/dL</option>
                <option value="mmol/L">mmol/L</option>
              </select>
            </div>
            <div>
              <label htmlFor="glucose-context" className="block text-xs font-medium text-slate-700">
                Meal context
              </label>
              <select
                id="glucose-context"
                value={context}
                onChange={(e) => setContext(e.target.value as GlucoseContext)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              >
                {(Object.keys(CONTEXT_LABELS) as GlucoseContext[]).map((key) => (
                  <option key={key} value={key}>
                    {CONTEXT_LABELS[key]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="glucose-device" className="block text-xs font-medium text-slate-700">
                Device (optional)
              </label>
              <input
                id="glucose-device"
                type="text"
                value={sourceDevice}
                onChange={(e) => setSourceDevice(e.target.value)}
                placeholder="Glucometer"
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
          </div>
          <div className="flex justify-end">
            <Button type="submit" size="sm" disabled={submitting}>
              {submitting ? "Saving…" : "Log glucose reading"}
            </Button>
          </div>
        </form>
      )}

      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-900">Recent glucose readings</h3>
        {readings.length === 0 ? (
          <p className="text-sm text-slate-500">No readings logged yet.</p>
        ) : (
          <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
            {readings.slice(0, 8).map((r) => (
              <li
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm"
              >
                <div>
                  <span className="font-semibold text-slate-900">{r.value_mg_dl} mg/dL</span>{" "}
                  <span className="text-xs text-slate-500">
                    ({r.value_mmol_l} mmol/L · {CONTEXT_LABELS[r.context]})
                  </span>
                  <div className="text-xs text-slate-500">
                    {new Date(r.measured_at).toLocaleString()}
                    {r.source_device ? ` · ${r.source_device}` : ""}
                  </div>
                </div>
                <ProvenanceBadge status={r.verification_status} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
