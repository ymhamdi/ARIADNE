"use client";

import React, { useState } from "react";
import { Alert, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { PharmacyApi } from "@/features/pharmacy-workspace/api";
import type { ReviewFlagType } from "@/features/pharmacy-workspace/types";

const FLAG_TYPES: Record<ReviewFlagType, string> = {
  possible_duplicate_therapy: "Possible duplicate therapy",
  dose_clarification_needed: "Dose needs clarification",
  interaction_check_requested: "Please check a possible interaction",
  other: "Other question for the prescriber",
};

export interface ReviewFlagFormProps {
  api: PharmacyApi;
  prescriptionId: string;
}

/**
 * Sends a question to the prescriber. It never blocks dispensing and never changes the prescription.
 * Without a backend endpoint (`createReviewFlag` is null) it says so instead of offering a dead form.
 */
export function ReviewFlagForm({ api, prescriptionId }: ReviewFlagFormProps) {
  const [flagType, setFlagType] = useState<ReviewFlagType>("dose_clarification_needed");
  const [explanation, setExplanation] = useState("");
  const [result, setResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [sending, setSending] = useState(false);

  const { createReviewFlag } = api;
  if (!createReviewFlag) {
    return (
      <p className="text-sm text-slate-600">
        Sending a question from here is not available yet. Contact the prescriber directly if a line needs
        clarification.
      </p>
    );
  }
  const send = createReviewFlag;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setResult(null);
    if (explanation.trim().length < 10) {
      setResult({ tone: "danger", text: "Describe what the prescriber should review (at least 10 characters)." });
      return;
    }
    setSending(true);
    try {
      await send(prescriptionId, { flag_type: flagType, explanation: explanation.trim() });
      setExplanation("");
      setResult({ tone: "success", text: "Sent to the prescriber for review." });
    } catch (err) {
      setResult({
        tone: "danger",
        text: err instanceof WaselCareApiError ? err.message : "The review request could not be sent.",
      });
    } finally {
      setSending(false);
    }
  }

  return (
    <form aria-label="Ask the prescriber to review" onSubmit={submit} noValidate className="space-y-3">
      <p className="text-xs text-slate-600">
        For the prescriber&apos;s professional review. It does not block dispensing.
      </p>
      {result && <Alert tone={result.tone}>{result.text}</Alert>}
      <label className="block text-sm text-slate-700">
        Reason
        <select
          className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
          value={flagType}
          onChange={(e) => setFlagType(e.target.value as ReviewFlagType)}
        >
          {Object.entries(FLAG_TYPES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label className="block text-sm text-slate-700">
        What should be reviewed?
        <textarea
          className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
          rows={3}
          maxLength={2000}
          value={explanation}
          onChange={(e) => setExplanation(e.target.value)}
        />
      </label>
      <Button type="submit" variant="secondary" disabled={sending}>
        {sending ? "Sending…" : "Send review request"}
      </Button>
    </form>
  );
}
