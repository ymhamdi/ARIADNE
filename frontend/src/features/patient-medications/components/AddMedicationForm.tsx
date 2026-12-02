"use client";

import React, { useState } from "react";
import { Plus } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import { DISPLAY, FOCUS, SURFACE, describeApiError } from "@/features/patient-dashboard";
import type { MedicationStatementCreate } from "@/features/patient-medications/types";

const LABEL = "mb-1.5 block text-sm font-medium text-stone-700";
const INPUT = `w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 placeholder:text-stone-400 focus:border-brand-600 ${FOCUS}`;

export interface AddMedicationFormProps {
  /** Resolves when the server has stored the entry; rejects with an API error. */
  onAdd: (body: MedicationStatementCreate) => Promise<unknown>;
}

/**
 * Lets the patient list a medicine they take (for example one bought without a prescription).
 * The entry is always self-reported: it never creates or changes a prescription.
 */
export function AddMedicationForm({ onAdd }: AddMedicationFormProps) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [dose, setDose] = useState("");
  const [frequency, setFrequency] = useState("");
  const [route, setRoute] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ title: string; message: string } | null>(null);
  const [added, setAdded] = useState<string | null>(null);

  function reset() {
    setName("");
    setDose("");
    setFrequency("");
    setRoute("");
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setAdded(null);
    if (name.trim().length < 2) {
      setError({ title: "Check your entry", message: "Enter the name of the medicine." });
      return;
    }
    setBusy(true);
    try {
      await onAdd({ drug_name: name, dose_text: dose, frequency, route });
      setAdded(name.trim());
      reset();
      setOpen(false);
    } catch (err) {
      const view = describeApiError(err);
      setError({ title: view.title, message: view.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="add-medication-heading" className={`${SURFACE} p-5 sm:p-6`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="add-medication-heading" className={`${DISPLAY} text-xl font-medium leading-tight text-stone-900`}>
            Something missing?
          </h2>
          <p className="mt-1 max-w-md text-sm leading-relaxed text-stone-500">
            Add a medicine you take, such as one bought without a prescription. It will show as
            self-reported until a clinician checks it.
          </p>
        </div>
        {!open && (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              setOpen(true);
              setAdded(null);
            }}
          >
            <Plus aria-hidden="true" className="mr-1 h-4 w-4" />
            Add a medicine
          </Button>
        )}
      </div>

      {added && (
        <Alert tone="success" title="Added to your list" className="mt-4">
          {added} is now on your list as self-reported.
        </Alert>
      )}
      {error && (
        <Alert tone="warning" title={error.title} className="mt-4">
          {error.message}
        </Alert>
      )}

      {open && (
        <form aria-label="Add a medicine" onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="med-name" className={LABEL}>
              Medicine name
            </label>
            <input
              id="med-name"
              type="text"
              required
              maxLength={200}
              autoComplete="off"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Paracetamol"
              className={INPUT}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="med-dose" className={LABEL}>
                Dose (optional)
              </label>
              <input id="med-dose" type="text" maxLength={100} value={dose} onChange={(e) => setDose(e.target.value)} placeholder="e.g. 500 mg" className={INPUT} />
            </div>
            <div>
              <label htmlFor="med-frequency" className={LABEL}>
                How often (optional)
              </label>
              <input id="med-frequency" type="text" maxLength={100} value={frequency} onChange={(e) => setFrequency(e.target.value)} placeholder="e.g. Once a day" className={INPUT} />
            </div>
            <div>
              <label htmlFor="med-route" className={LABEL}>
                How you take it (optional)
              </label>
              <input id="med-route" type="text" maxLength={100} value={route} onChange={(e) => setRoute(e.target.value)} placeholder="e.g. By mouth" className={INPUT} />
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={busy}>
              {busy ? "Saving…" : "Add to my list"}
            </Button>
            <Button
              type="button"
              variant="ghost"
              disabled={busy}
              onClick={() => {
                setOpen(false);
                setError(null);
                reset();
              }}
            >
              Cancel
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}
