"use client";

import React, { useState } from "react";
import { Alert, Button, Card } from "@/components/ui";
import type { PatientIdResolution } from "@/features/patient-dashboard/hooks";

export interface PatientScopeProps {
  resolution: PatientIdResolution;
  /** Rendered only once a patient ID is known, so nothing is fetched without one. */
  children: (patientId: string) => React.ReactNode;
}

function MissingProfileOnboarding({
  defaultFirstName,
  defaultLastName,
  onCreateProfile,
  onClaimProfile,
}: Extract<PatientIdResolution, { status: "missing_profile" }>) {
  const [firstName, setFirstName] = useState(defaultFirstName);
  const [lastName, setLastName] = useState(defaultLastName);
  const [claimCode, setClaimCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!firstName.trim() || !lastName.trim()) {
      setError("Please enter both your first and last name.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onCreateProfile(firstName, lastName);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create your patient profile.");
    } finally {
      setBusy(false);
    }
  }

  async function handleClaim(e: React.FormEvent) {
    e.preventDefault();
    if (!claimCode.trim()) {
      setError("Enter the one-time claim code given by your clinic.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onClaimProfile(claimCode);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not claim this code.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card
      title="Set up your patient record"
      subtitle="Link your account to a new longitudinal health record or claim an existing one from your clinic."
    >
      <div className="space-y-6">
        {error && <Alert tone="danger">{error}</Alert>}

        <form onSubmit={(e) => void handleCreate(e)} className="space-y-3">
          <h3 className="text-sm font-semibold text-stone-800">Start a new patient profile</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-sm">
              <span className="text-stone-600">First name</span>
              <input
                type="text"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900"
                required
              />
            </label>
            <label className="block text-sm">
              <span className="text-stone-600">Last name</span>
              <input
                type="text"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900"
                required
              />
            </label>
          </div>
          <Button type="submit" disabled={busy}>
            {busy ? "Creating…" : "Create my patient record"}
          </Button>
        </form>

        <div className="border-t border-stone-200 pt-4">
          <form onSubmit={(e) => void handleClaim(e)} className="space-y-3">
            <h3 className="text-sm font-semibold text-stone-800">Or claim a clinic record</h3>
            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                placeholder="Paste one-time claim code"
                value={claimCode}
                onChange={(e) => setClaimCode(e.target.value)}
                className="min-w-[240px] flex-1 rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900"
              />
              <Button type="submit" variant="secondary" disabled={busy}>
                Claim record
              </Button>
            </div>
          </form>
        </div>
      </div>
    </Card>
  );
}

export function PatientScope({ resolution, children }: PatientScopeProps) {
  if (resolution.status === "resolved") return <>{children(resolution.patientId)}</>;

  if (resolution.status === "loading") {
    return (
      <div role="status" aria-live="polite" className="rounded-xl border border-stone-200 bg-white p-6 text-sm text-stone-600">
        Loading your patient record…
      </div>
    );
  }

  if (resolution.status === "missing_profile") {
    return <MissingProfileOnboarding {...resolution} />;
  }

  if (resolution.status === "error") {
    return (
      <Alert tone="danger" title="Could not load your patient record">
        {resolution.message}
      </Alert>
    );
  }

  return (
    <Alert tone="warning" title="Patient record not linked yet">
      You are signed in, but ARIADNE cannot yet look up which patient record belongs to your
      account. This integration is still pending, so no health data was requested. Developers can
      run the app with <code>NEXT_PUBLIC_USE_MOCKS=true</code> to use synthetic data.
    </Alert>
  );
}
