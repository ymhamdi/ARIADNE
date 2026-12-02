"use client";

import React, { useState } from "react";
import { Alert, Button } from "@/components/ui";
import { formatFactValue, humanize } from "@/features/document-vault/format";
import type { FactValue } from "@/features/document-vault/types";

export interface FactCorrectionFormProps {
  /** The value exactly as extracted; it is never mutated (corrections are non-destructive). */
  original: Record<string, FactValue>;
  busy?: boolean;
  onSubmit: (corrected: Record<string, FactValue>, comment: string) => void;
  onCancel: () => void;
}

type Primitive = string | number | boolean | null;

function isPrimitive(value: FactValue): value is Primitive {
  return value === null || typeof value !== "object";
}

function toInput(value: Primitive): string {
  return value === null ? "" : String(value);
}

/** Parses a field back to the original's type. Returns `undefined` when the input is invalid. */
function fromInput(raw: string, original: Primitive): Primitive | undefined {
  const trimmed = raw.trim();
  if (typeof original === "number") {
    if (trimmed === "") return null;
    const n = Number(trimmed);
    return Number.isFinite(n) ? n : undefined;
  }
  if (typeof original === "boolean") return trimmed === "true";
  return trimmed === "" ? null : trimmed;
}

/**
 * Edits the fields the extractor actually returned. The fact's shape is an open object (Member 6
 * extractor), so the form adapts to its keys rather than assuming a schema per category.
 * Nested values are shown read-only.
 */
export function FactCorrectionForm({ original, busy = false, onSubmit, onCancel }: FactCorrectionFormProps) {
  const keys = Object.keys(original);
  const [inputs, setInputs] = useState<Record<string, string>>(() =>
    Object.fromEntries(keys.filter((k) => isPrimitive(original[k])).map((k) => [k, toInput(original[k] as Primitive)])),
  );
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const corrected: Record<string, FactValue> = { ...original };
    let changed = false;
    for (const key of Object.keys(inputs)) {
      const parsed = fromInput(inputs[key], original[key] as Primitive);
      if (parsed === undefined) {
        setError(`"${humanize(key)}" must be a number.`);
        return;
      }
      corrected[key] = parsed;
      if (parsed !== original[key]) changed = true;
    }
    if (!changed) {
      setError("Change at least one value, or use Confirm if everything is correct.");
      return;
    }
    setError(null);
    onSubmit(corrected, comment.trim());
  }

  return (
    <form aria-label="Correct this item" onSubmit={handleSubmit} className="space-y-3 rounded-lg border border-stone-200 bg-white/80 p-4">
      {error && <Alert tone="warning">{error}</Alert>}
      {keys.map((key) => {
        const value = original[key];
        const id = `correct-${key}`;
        if (!isPrimitive(value)) {
          return (
            <div key={key}>
              <p className="text-xs font-medium text-stone-600">{humanize(key)} (cannot be edited here)</p>
              <p className="text-sm text-stone-800">{formatFactValue(value)}</p>
            </div>
          );
        }
        if (typeof value === "boolean") {
          return (
            <div key={key}>
              <label htmlFor={id} className="mb-1 block text-xs font-medium text-stone-600">
                {humanize(key)}
              </label>
              <select
                id={id}
                value={inputs[key]}
                onChange={(e) => setInputs((s) => ({ ...s, [key]: e.target.value }))}
                className="rounded-lg border border-stone-300 bg-white px-2 py-1.5 text-sm focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/40"
              >
                <option value="true">Yes</option>
                <option value="false">No</option>
              </select>
            </div>
          );
        }
        return (
          <div key={key}>
            <label htmlFor={id} className="mb-1 block text-xs font-medium text-stone-600">
              {humanize(key)}
            </label>
            <input
              id={id}
              type={typeof value === "number" ? "number" : "text"}
              step={typeof value === "number" ? "any" : undefined}
              value={inputs[key]}
              onChange={(e) => setInputs((s) => ({ ...s, [key]: e.target.value }))}
              className="w-full rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/40"
            />
          </div>
        );
      })}
      <div>
        <label htmlFor="correct-comment" className="mb-1 block text-xs font-medium text-stone-600">
          Note (optional)
        </label>
        <textarea
          id="correct-comment"
          rows={2}
          maxLength={500}
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          className="w-full rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/40"
        />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={busy}>
          Save correction & confirm
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onCancel} disabled={busy}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
