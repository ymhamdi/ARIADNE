"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Alert, Button, Card } from "@/components/ui";
import { AppShell } from "@/components/layout/AppShell";
import { apiRequest, WaselCareApiError } from "@/lib/api-client/client";
import { useAuth } from "@/lib/auth/auth-context";

function ClaimFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { getApiContext } = useAuth();
  const initialCode = searchParams.get("code")?.trim() ?? "";

  const [claimCode, setClaimCode] = useState(initialCode);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [claimedPatientId, setClaimedPatientId] = useState<string | null>(null);

  useEffect(() => {
    if (initialCode) setClaimCode(initialCode);
  }, [initialCode]);

  async function handleClaim(e: React.FormEvent) {
    e.preventDefault();
    if (!claimCode.trim()) {
      setError("Enter the one-time claim code from your clinic or doctor.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const res = await apiRequest<{ patient: { id: string } }>(
        "/patients/claim",
        {
          method: "POST",
          body: JSON.stringify({ claim_code: claimCode.trim() }),
        },
        getApiContext(),
      );
      setClaimedPatientId(res.patient.id);
    } catch (err) {
      setError(
        err instanceof WaselCareApiError
          ? `${err.code}: ${err.message}`
          : "Could not claim this record. Check that the code is valid and unused.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell title="Claim Clinic Record">
      <div className="mx-auto max-w-lg py-4">
        {claimedPatientId ? (
          <Alert tone="success" title="Record claimed">
            <p className="mt-1 text-sm">
              Your clinic record is now linked to your WaselCare account.
            </p>
            <div className="mt-3">
              <Button size="sm" onClick={() => router.push("/patient/dashboard")}>
                Open My Dashboard
              </Button>
            </div>
          </Alert>
        ) : (
          <Card
            title="Link your provisional clinic record"
            subtitle="Scan the QR code or enter the one-time claim code given by your doctor or clinic."
          >
            <form onSubmit={handleClaim} className="space-y-4">
              {error && <Alert tone="danger">{error}</Alert>}
              <div>
                <label htmlFor="claim-code-input" className="mb-1 block text-sm font-medium text-stone-800">
                  One-time claim code
                </label>
                <input
                  id="claim-code-input"
                  type="text"
                  value={claimCode}
                  onChange={(e) => setClaimCode(e.target.value)}
                  placeholder="Paste claim code"
                  className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2 font-mono text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>
              <div className="flex items-center gap-3">
                <Button type="submit" disabled={submitting}>
                  {submitting ? "Claiming..." : "Claim my record"}
                </Button>
                <Link href="/patient/dashboard" className="text-sm font-medium text-stone-600 underline">
                  Cancel
                </Link>
              </div>
            </form>
          </Card>
        )}
      </div>
    </AppShell>
  );
}

export default function PatientClaimPage() {
  return (
    <Suspense fallback={<p className="p-6 text-sm text-stone-500">Loading claim form...</p>}>
      <ClaimFormContent />
    </Suspense>
  );
}
