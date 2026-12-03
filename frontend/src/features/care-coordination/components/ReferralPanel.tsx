"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Alert, Badge, Button, Card } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import { dueDateToIso, type CoordinationApi } from "@/features/care-coordination/api";
import type { ReferralDTO, ReferralStatus } from "@/features/care-coordination/types";

const STATUS: Record<ReferralStatus, { label: string; tone: "info" | "success" | "neutral" | "warning" }> = {
  requested: { label: "Requested", tone: "info" },
  accepted: { label: "Accepted", tone: "info" },
  completed: { label: "Completed", tone: "success" },
  declined: { label: "Declined", tone: "warning" },
  cancelled: { label: "Cancelled", tone: "neutral" },
};
/** Suggestions only; any specialty can be typed. */
const SPECIALTIES = [
  "Cardiology",
  "Endocrinology",
  "Nephrology",
  "Neurology",
  "Oncology",
  "Ophthalmology",
  "Pulmonology",
  "Rheumatology",
];
const FIELD = "mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm";

export interface ReferralPanelProps {
  patientId: string;
  api: CoordinationApi;
  canCreate: boolean;
  /** Called after a referral created a linked follow-up task, so task boards can refresh. */
  onTaskCreated?: () => void;
  now?: () => Date;
}

export function ReferralPanel({
  patientId,
  api,
  canCreate,
  onTaskCreated,
  now = () => new Date(),
}: ReferralPanelProps) {
  const [referrals, setReferrals] = useState<ReferralDTO[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [specialty, setSpecialty] = useState("");
  const [reason, setReason] = useState("");
  const [followUp, setFollowUp] = useState("");
  const [result, setResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      setReferrals(await api.listReferrals(patientId));
    } catch (err) {
      setLoadError(err instanceof WaselCareApiError ? err.message : "Referrals could not be loaded.");
    }
  }, [api, patientId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setResult(null);
    const followUpIso = dueDateToIso(followUp);
    const problems: string[] = [];
    if (specialty.trim().length < 2) problems.push("Enter the specialty.");
    if (reason.trim().length < 2) problems.push("Explain the reason for the referral.");
    if (!event.currentTarget.checkValidity()) problems.push("The follow-up date is not complete.");
    if (followUp && (!followUpIso || new Date(followUpIso).getTime() <= now().getTime())) {
      problems.push("The follow-up date must be in the future.");
    }
    if (problems.length) {
      setResult({ tone: "danger", text: problems.join(" ") });
      return;
    }
    setSaving(true);
    try {
      const referral = await api.createReferral(patientId, {
        target_specialty: specialty.trim(),
        reason: reason.trim(),
        follow_up_due_at: followUpIso,
      });
      setSpecialty("");
      setReason("");
      setFollowUp("");
      setResult({
        tone: "success",
        text: referral.follow_up_task_id
          ? `Referral to ${referral.target_specialty} sent, with a follow-up task.`
          : `Referral to ${referral.target_specialty} sent.`,
      });
      if (referral.follow_up_task_id) onTaskCreated?.();
      await load();
    } catch (err) {
      setResult({
        tone: "danger",
        text: err instanceof WaselCareApiError ? err.message : "The referral could not be saved.",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card title="Referrals" subtitle="Specialist referrals and whether a follow-up is being tracked.">
      {loadError && <Alert tone="danger">{loadError}</Alert>}
      {!loadError && referrals === null && <p className="text-sm text-slate-500">Loading referrals…</p>}
      {referrals && referrals.length === 0 && <p className="text-sm text-slate-500">No referrals yet.</p>}
      {referrals && referrals.length > 0 && (
        <ul aria-label="Referrals" className="mb-4 space-y-2">
          {referrals.map((r) => (
            <li key={r.id} className="rounded-lg border border-slate-200 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-semibold text-slate-900">{r.target_specialty}</p>
                <Badge tone={STATUS[r.status].tone}>{STATUS[r.status].label}</Badge>
              </div>
              <p className="mt-1 text-sm text-slate-700">{r.reason}</p>
              <p className="mt-1 text-xs text-slate-500">
                {r.follow_up_task_id ? "Follow-up visit tracked as a care task" : "No follow-up task"}
              </p>
            </li>
          ))}
        </ul>
      )}

      {canCreate && (
        <form aria-label="New referral" onSubmit={submit} noValidate className="space-y-3 border-t border-slate-100 pt-3">
          {result && <Alert tone={result.tone}>{result.text}</Alert>}
          <label className="block text-sm text-slate-700">
            Specialty
            <input
              className={FIELD}
              list="referral-specialties"
              maxLength={100}
              value={specialty}
              onChange={(e) => setSpecialty(e.target.value)}
            />
            <datalist id="referral-specialties">
              {SPECIALTIES.map((s) => (
                <option key={s} value={s} />
              ))}
            </datalist>
          </label>
          <label className="block text-sm text-slate-700">
            Reason for referral
            <textarea
              className={FIELD}
              rows={2}
              maxLength={4000}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
          <label className="block text-sm text-slate-700">
            Track the specialist visit by (optional)
            <input
              type="date"
              className={FIELD}
              value={followUp}
              onChange={(e) => setFollowUp(e.target.value)}
            />
          </label>
          <Button type="submit" disabled={saving}>
            {saving ? "Sending…" : "Send referral"}
          </Button>
        </form>
      )}
    </Card>
  );
}
