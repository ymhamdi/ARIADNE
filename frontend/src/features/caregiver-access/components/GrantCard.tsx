"use client";

import React, { useState } from "react";
import { Check, UserRound } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import { describeApiError, formatDateOnly } from "@/features/patient-dashboard";
import { describeActions } from "@/features/caregiver-access/permissions";
import type { AccessGrantDTO, GrantStatus } from "@/features/caregiver-access/types";
import { recordTrustedAction } from "@/features/trust-ledger/actions";
import { RecordTrustSeal } from "@/features/trust-ledger/components/TrustSeal";

const STATUS: Record<GrantStatus, { label: string; className: string }> = {
  active: { label: "Active", className: "border-brand-100 bg-brand-50 text-brand-700" },
  revoked: { label: "Removed", className: "border-stone-200 bg-stone-50 text-stone-600" },
  expired: { label: "Ended", className: "border-stone-200 bg-stone-50 text-stone-600" },
};

/**
 * Grants carry only the caregiver's user ID (no name). Until the backend returns a display name,
 * show a short, stable reference rather than the full ID.
 */
export function caregiverLabel(grant: Pick<AccessGrantDTO, "grantee_user_id">): string {
  const id = grant.grantee_user_id ?? "";
  return id ? `Caregiver account ···${id.slice(-4)}` : "Caregiver account";
}

export interface GrantCardProps {
  grant: AccessGrantDTO;
  /** Resolves when the server has revoked the grant. Omit for history items. */
  onRevoke?: (grantId: string) => Promise<unknown>;
}

export function GrantCard({ grant, onRevoke }: GrantCardProps) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const titleId = `grant-${grant.id}`;
  const active = grant.status === "active";
  const status = STATUS[grant.status];

  async function revoke() {
    if (!onRevoke) return;
    setBusy(true);
    setError(null);
    try {
      await onRevoke(grant.id);
      setConfirming(false);
      // Receipt AFTER the server removed the access; never blocks it.
      void recordTrustedAction({
        kind: "consent.revoked",
        actor: "patient",
        subjectId: grant.id,
        payload: {
          grant_id: grant.id,
          patient_id: grant.patient_id,
          grantee_user_id: grant.grantee_user_id,
          decision: "revoked",
        },
      });
    } catch (err) {
      const view = describeApiError(err);
      setError(`${view.title}: ${view.message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article
      aria-labelledby={titleId}
      className={`rounded-xl border p-5 shadow-[0_1px_2px_rgba(41,37,36,0.04)] ${
        active ? "border-stone-200/80 bg-white" : "border-stone-200/70 bg-stone-50/70"
      }`}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex min-w-0 gap-3">
          <span
            aria-hidden="true"
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${
              active ? "bg-brand-50 text-brand-700" : "bg-stone-100 text-stone-400"
            }`}
          >
            <UserRound className="h-5 w-5" strokeWidth={1.75} />
          </span>
          <div className="min-w-0">
            <h3 id={titleId} className={`text-[15px] font-medium ${active ? "text-stone-900" : "text-stone-500"}`}>
              {caregiverLabel(grant)}
            </h3>
            <p className="text-xs text-stone-500">
              Since {formatDateOnly(grant.valid_from)}
              {grant.status === "revoked" && grant.revoked_at && ` · removed ${formatDateOnly(grant.revoked_at)}`}
              {grant.status !== "revoked" &&
                (grant.valid_until ? ` · until ${formatDateOnly(grant.valid_until)}` : " · no end date")}
            </p>
          </div>
        </div>
        <span
          className={`inline-flex shrink-0 items-center self-start rounded-full border px-2.5 py-0.5 text-xs font-medium ${status.className}`}
        >
          {status.label}
        </span>
      </div>

      <RecordTrustSeal subjectId={grant.id} className="mt-3" />

      <ul aria-label="What they can do" className="mt-4 space-y-1.5">
        {describeActions(grant.permitted_actions).map((label) => (
          <li key={label} className={`flex items-center gap-2 text-sm ${active ? "text-stone-700" : "text-stone-500"}`}>
            <Check aria-hidden="true" className="h-3.5 w-3.5 shrink-0 text-brand-600" />
            {label}
          </li>
        ))}
      </ul>

      {error && (
        <Alert tone="warning" className="mt-3">
          {error}
        </Alert>
      )}

      {active && onRevoke && !confirming && (
        <div className="mt-4 border-t border-stone-100 pt-4">
          <Button size="sm" variant="secondary" onClick={() => setConfirming(true)}>
            Remove access
          </Button>
        </div>
      )}

      {active && onRevoke && confirming && (
        <div role="group" aria-label="Confirm removing access" className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3.5">
          <p className="text-sm text-rose-950">
            Remove this person&apos;s access now? They will lose access straight away. You can invite
            them again later.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" variant="danger" disabled={busy} onClick={() => void revoke()}>
              {busy ? "Removing…" : "Yes, remove access"}
            </Button>
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => setConfirming(false)}>
              Cancel
            </Button>
          </div>
        </div>
      )}
    </article>
  );
}
