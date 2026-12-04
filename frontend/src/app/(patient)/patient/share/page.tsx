"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Alert, Button, Card } from "@/components/ui";
import { PatientScope, usePatientId } from "@/features/patient-dashboard";
import type { ClinicianShareQrResolveDTO } from "@/features/doctor-workspace";
import { apiRequest, WaselCareApiError } from "@/lib/api-client/client";
import { useAuth } from "@/lib/auth/auth-context";
import type { DataCategory } from "@/lib/types/contracts";

const CATEGORY_LABELS: Record<DataCategory, string> = {
  profile: "Profile & demographics",
  allergies: "Allergies & reactions",
  general_conditions: "General conditions",
  observations: "Observations & vitals",
  documents: "Documents & reports",
  medications: "Medications",
  prescriptions: "Prescriptions",
  encounters: "Consultation notes",
  care_tasks: "Care tasks",
  appointments: "Appointments",
  cancer: "Oncology record",
  diabetes: "Diabetes record",
};

const ALL_CATEGORIES = Object.keys(CATEGORY_LABELS) as DataCategory[];

const DURATION_OPTIONS = [
  { label: "7 days", days: 7 },
  { label: "30 days", days: 30 },
  { label: "6 months", days: 180 },
  { label: "Until I revoke it", days: null },
] as const;

function ShareApprovalContent({ patientId }: { patientId: string }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { getApiContext } = useAuth();
  const token = searchParams.get("token")?.trim() ?? "";

  const [resolved, setResolved] = useState<ClinicianShareQrResolveDTO | null>(null);
  const [loading, setLoading] = useState(Boolean(token));
  const [error, setError] = useState<string | null>(null);
  const [selectedCategories, setSelectedCategories] = useState<DataCategory[]>([]);
  const [durationDays, setDurationDays] = useState<number | null>(30);
  const [submitting, setSubmitting] = useState(false);
  const [approved, setApproved] = useState(false);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    apiRequest<ClinicianShareQrResolveDTO>(
      `/workspaces/share-qr/resolve?token=${encodeURIComponent(token)}`,
      {},
      getApiContext(),
    )
      .then((data) => {
        if (cancelled) return;
        setResolved(data);
        setSelectedCategories(data.suggested_categories);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(
          err instanceof WaselCareApiError
            ? err.message
            : "This share QR code is invalid or has expired.",
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token, getApiContext]);

  function toggleCategory(cat: DataCategory) {
    setSelectedCategories((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat],
    );
  }

  async function handleApprove(e: React.FormEvent) {
    e.preventDefault();
    if (!resolved || selectedCategories.length === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      const validUntil =
        durationDays === null
          ? null
          : new Date(Date.now() + durationDays * 86_400_000).toISOString();

      await apiRequest(
        `/patients/${encodeURIComponent(patientId)}/access-grants`,
        {
          method: "POST",
          body: JSON.stringify({
            grantee_user_id: resolved.clinician_user_id,
            grantee_org_id: resolved.organization_id,
            grant_type: "clinician_share",
            permitted_actions: ["read", "write"],
            data_categories: selectedCategories,
            purpose: "treatment",
            valid_until: validUntil,
          }),
        },
        getApiContext(),
      );
      setApproved(true);
    } catch (err) {
      setError(
        err instanceof WaselCareApiError
          ? `${err.code}: ${err.message}`
          : "Could not grant access. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (!token) {
    return (
      <Card title="Share with a doctor" subtitle="No share token was provided in this link.">
        <p className="text-sm text-stone-600">
          Ask your doctor to display their Share QR code, scan it with your camera, or paste the share link in{" "}
          <Link href="/patient/sharing" className="font-semibold text-teal-800 underline">
            Sharing
          </Link>
          .
        </p>
      </Card>
    );
  }

  if (loading) {
    return (
      <Card title="Verifying doctor QR code...">
        <p className="text-sm text-stone-600">Checking the doctor and clinic details...</p>
      </Card>
    );
  }

  if (approved && resolved) {
    return (
      <Alert tone="success" title="Access granted">
        <p className="mt-1 text-sm">
          <strong>{resolved.clinician_name}</strong> ({resolved.organization_name}) can now view the{" "}
          {selectedCategories.length} categories you selected. You can revoke this anytime from your Sharing page.
        </p>
        <div className="mt-3 flex gap-2">
          <Button size="sm" onClick={() => router.push("/patient/sharing")}>
            Go to Sharing
          </Button>
          <Button size="sm" variant="secondary" onClick={() => router.push("/patient/dashboard")}>
            Back to Dashboard
          </Button>
        </div>
      </Alert>
    );
  }

  if (error && !resolved) {
    return (
      <div className="space-y-4">
        <Alert tone="danger" title="Could not open share request">
          {error}
        </Alert>
        <Link href="/patient/sharing" className="inline-block text-sm font-semibold text-teal-800 underline">
          Return to Sharing
        </Link>
      </div>
    );
  }

  if (!resolved) return null;

  return (
    <Card
      title="Approve doctor access"
      subtitle={`${resolved.clinician_name} at ${resolved.organization_name} is asking to access your health record.`}
    >
      <form onSubmit={handleApprove} className="space-y-5">
        {error && <Alert tone="danger">{error}</Alert>}

        <div>
          <p className="mb-2 text-sm font-medium text-stone-800">
            Choose what {resolved.clinician_name} can see:
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            {ALL_CATEGORIES.map((cat) => {
              const checked = selectedCategories.includes(cat);
              return (
                <label
                  key={cat}
                  className="flex cursor-pointer items-center gap-2.5 rounded-lg border border-stone-200 px-3 py-2 text-sm hover:bg-stone-50"
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleCategory(cat)}
                    className="h-4 w-4 rounded border-stone-300 text-teal-700 focus:ring-teal-700"
                  />
                  <span>{CATEGORY_LABELS[cat]}</span>
                </label>
              );
            })}
          </div>
          {selectedCategories.length === 0 && (
            <p className="mt-1 text-xs text-rose-700">Select at least one category to share.</p>
          )}
        </div>

        <div>
          <label htmlFor="share-duration" className="mb-1.5 block text-sm font-medium text-stone-800">
            Access duration
          </label>
          <select
            id="share-duration"
            value={durationDays === null ? "forever" : String(durationDays)}
            onChange={(e) => setDurationDays(e.target.value === "forever" ? null : Number(e.target.value))}
            className="w-full max-w-xs rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
          >
            {DURATION_OPTIONS.map((opt) => (
              <option key={opt.label} value={opt.days === null ? "forever" : String(opt.days)}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap gap-2 pt-2">
          <Button type="submit" disabled={submitting || selectedCategories.length === 0}>
            {submitting ? "Granting access..." : "Approve & Share"}
          </Button>
          <Button type="button" variant="ghost" onClick={() => router.push("/patient/sharing")}>
            Cancel
          </Button>
        </div>
      </form>
    </Card>
  );
}

export default function PatientSharePage() {
  const resolution = usePatientId();

  return (
    <Suspense fallback={<p className="p-6 text-sm text-stone-500">Loading share request...</p>}>
      <PatientScope resolution={resolution}>
        {(patientId) => <ShareApprovalContent patientId={patientId} />}
      </PatientScope>
    </Suspense>
  );
}
