"use client";

import React, { useState } from "react";
import { Alert, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { PharmacyApi } from "@/features/pharmacy-workspace/api";
import type { PharmacyPrescriptionDTO } from "@/features/pharmacy-workspace/types";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const FIELD = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm";

export interface PrescriptionLookupProps {
  api: PharmacyApi;
  onVerified: (prescription: PharmacyPrescriptionDTO) => void;
}

export function PrescriptionLookup({ api, onVerified }: PrescriptionLookupProps) {
  const [prescriptionId, setPrescriptionId] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);

  async function verify(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const id = prescriptionId.trim();
    if (!UUID_RE.test(id)) {
      setError("Enter the prescription number exactly as printed (36 characters).");
      return;
    }
    if (code.trim().length < 4) {
      setError("Enter the verification code the patient shows you.");
      return;
    }
    setChecking(true);
    try {
      onVerified(await api.verifyPrescription({ prescription_id: id, verification_code: code.trim() }));
      setCode("");
    } catch (err) {
      // One message for a wrong code and an unknown number: ids cannot be probed from here.
      setError(
        err instanceof WaselCareApiError && (err.status === 403 || err.status === 404)
          ? "This prescription could not be verified. Check the number and the code with the patient."
          : "Verification is unavailable right now. Please try again.",
      );
    } finally {
      setChecking(false);
    }
  }

  return (
    <form aria-label="Verify a prescription" onSubmit={verify} noValidate className="space-y-3">
      {error && <Alert tone="danger">{error}</Alert>}
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="text-sm text-slate-700 sm:col-span-2">
          Prescription number
          <input
            className={`${FIELD} font-mono`}
            value={prescriptionId}
            autoComplete="off"
            onChange={(e) => setPrescriptionId(e.target.value)}
          />
        </label>
        <label className="text-sm text-slate-700">
          Verification code
          <input
            className={`${FIELD} font-mono uppercase`}
            value={code}
            autoComplete="off"
            onChange={(e) => setCode(e.target.value)}
          />
        </label>
      </div>
      <Button type="submit" disabled={checking}>
        {checking ? "Verifying…" : "Verify prescription"}
      </Button>
    </form>
  );
}
