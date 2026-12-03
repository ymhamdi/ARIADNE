"use client";

import React, { useState } from "react";
import { Alert, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { PharmacyApi } from "@/features/pharmacy-workspace/api";
import type { PharmacyPrescriptionDTO } from "@/features/pharmacy-workspace/types";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
/** Same bounds as Member 2's `PharmacyVerifyRequest`. */
const CODE_MIN = 6;
const CODE_MAX = 128;
const FIELD = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm";

function failureMessage(err: unknown): string {
  if (err instanceof WaselCareApiError) {
    if (err.code === "ACCESS_DENIED_ROLE") {
      return "Only a pharmacist can verify prescriptions. Check the workspace you selected.";
    }
    // One message for a wrong code and an unknown number: ids cannot be probed from here.
    if (err.status === 403 || err.status === 404) {
      return "This prescription could not be verified. Check the number and the code with the patient.";
    }
    // Only reachable with the right code, so naming the reason reveals nothing new.
    if (err.code === "INVALID_STATE_TRANSITION") {
      return `${err.message}. The patient should contact the prescriber.`;
    }
  }
  return "Verification is unavailable right now. Please try again.";
}

export interface PrescriptionLookupProps {
  api: PharmacyApi;
  /** Receives the code too: the server asks for it again on every dispense. */
  onVerified: (prescription: PharmacyPrescriptionDTO, verificationCode: string) => void;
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
    // Codes never contain spaces, but a copied or wrapped one may. Letter case is kept: it matters.
    const typedCode = code.replace(/\s+/g, "");
    if (typedCode.length < CODE_MIN || typedCode.length > CODE_MAX) {
      setError("Enter the whole verification code the patient shows you.");
      return;
    }
    setChecking(true);
    try {
      const prescription = await api.verifyPrescription({ prescription_id: id, verification_code: typedCode });
      setCode("");
      onVerified(prescription, typedCode);
    } catch (err) {
      setError(failureMessage(err));
    } finally {
      setChecking(false);
    }
  }

  return (
    <form aria-label="Verify a prescription" onSubmit={verify} noValidate className="space-y-3">
      {error && <Alert tone="danger">{error}</Alert>}
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-sm text-slate-700">
          Prescription number
          <input
            className={`${FIELD} font-mono`}
            value={prescriptionId}
            autoComplete="off"
            spellCheck={false}
            onChange={(e) => setPrescriptionId(e.target.value)}
          />
        </label>
        <label className="text-sm text-slate-700">
          Verification code
          <input
            className={`${FIELD} font-mono`}
            value={code}
            autoComplete="off"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            aria-describedby="verification-code-hint"
            onChange={(e) => setCode(e.target.value)}
          />
        </label>
      </div>
      <p id="verification-code-hint" className="text-xs text-slate-500">
        Capital and small letters matter in the code.
      </p>
      <Button type="submit" disabled={checking}>
        {checking ? "Verifying…" : "Verify prescription"}
      </Button>
    </form>
  );
}
