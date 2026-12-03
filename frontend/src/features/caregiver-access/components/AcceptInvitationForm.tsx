"use client";

import React, { useState } from "react";
import { Alert, Button } from "@/components/ui";
import { DISPLAY, FOCUS, SURFACE, describeApiError } from "@/features/patient-dashboard";
import { WaselCareApiError } from "@/lib/api-client/client";

export interface AcceptInvitationFormProps {
  onAccept: (code: string) => Promise<void>;
}

/** What went wrong with the code itself; anything else falls back to the shared wording. */
function describeAcceptError(err: unknown): { title: string; message: string } {
  if (err instanceof WaselCareApiError) {
    if (err.status === 404) {
      return { title: "Code not recognised", message: "Check that you copied the whole code, then try again." };
    }
    if (err.code === "INVALID_STATE_TRANSITION") {
      return { title: "Code already used", message: "Each code works once. Ask for a new invitation." };
    }
    if (err.code === "CONSENT_REVOKED_OR_EXPIRED") {
      return { title: "Code no longer valid", message: "It expired or was withdrawn. Ask for a new invitation." };
    }
  }
  const view = describeApiError(err);
  return { title: view.title, message: view.message };
}

/** The caregiver enters the one-time code the patient gave them. Accepting creates the access. */
export function AcceptInvitationForm({ onAccept }: AcceptInvitationFormProps) {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [error, setError] = useState<{ title: string; message: string } | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setAccepted(false);
    const value = code.trim();
    if (!value) {
      setError({ title: "Check your entry", message: "Enter the invitation code you were given." });
      return;
    }
    setBusy(true);
    try {
      await onAccept(value);
      setCode("");
      setAccepted(true);
    } catch (err) {
      setError(describeAcceptError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="accept-heading" className={`${SURFACE} max-w-2xl p-5 sm:p-6`}>
      <h2 id="accept-heading" className={`${DISPLAY} text-xl font-medium leading-tight text-stone-900`}>
        Have an invitation code?
      </h2>
      <p className="mt-1 text-sm leading-relaxed text-stone-500">
        The person you help creates it on their Sharing page and gives it to you. It works once.
      </p>
      {accepted && (
        <Alert tone="success" title="Invitation accepted" className="mt-4">
          You can now see what this person chose to share with you.
        </Alert>
      )}
      {error && (
        <Alert tone="warning" title={error.title} className="mt-4">
          {error.message}
        </Alert>
      )}
      <form aria-label="Accept an invitation" onSubmit={handleSubmit} className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="grow">
          <label htmlFor="cg-code" className="mb-1.5 block text-sm font-medium text-stone-700">
            Invitation code
          </label>
          <input
            id="cg-code"
            type="text"
            autoComplete="off"
            spellCheck={false}
            maxLength={200}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            className={`w-full rounded-lg border border-stone-300 bg-white px-3 py-2 font-mono text-sm text-stone-900 focus:border-brand-600 ${FOCUS}`}
          />
        </div>
        <Button type="submit" disabled={busy}>
          {busy ? "Checking…" : "Accept invitation"}
        </Button>
      </form>
    </section>
  );
}
