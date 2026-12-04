"use client";

import React, { useState } from "react";
import { ChevronDown, Mail, Users } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import {
  DataSourceTag,
  DISPLAY,
  EmptyState,
  FOCUS,
  LoadingBlock,
  PageHeader,
  Panel,
  describeApiError,
  formatDateOnly,
  formatDateTime,
} from "@/features/patient-dashboard";
import type { SharingApi } from "@/features/caregiver-access/api";
import { describeActions } from "@/features/caregiver-access/permissions";
import { useSharing } from "@/features/caregiver-access/hooks";
import { GrantCard } from "@/features/caregiver-access/components/GrantCard";
import { InviteCaregiverForm } from "@/features/caregiver-access/components/InviteCaregiverForm";
import type {
  AccessEventDTO,
  CaregiverInvitationCreate,
  CaregiverInvitationDTO,
} from "@/features/caregiver-access/types";
import { recordTrustedAction } from "@/features/trust-ledger/actions";
import { RecordTrustSeal } from "@/features/trust-ledger/components/TrustSeal";
import { IntegrityLog } from "@/features/trust-ledger/components/IntegrityLog";

export interface SharingCenterProps {
  patientId: string;
  api: SharingApi;
}

const SECTION_HEADING = `${DISPLAY} text-xl font-medium leading-tight text-stone-900`;

const ROLE_LABELS: Record<string, string> = {
  caregiver: "A caregiver",
  clinician: "A clinician",
  pharmacist: "A pharmacist",
  clinic_staff: "Clinic staff",
  admin: "An administrator",
};

function describeEvent(e: AccessEventDTO): string {
  const who = ROLE_LABELS[e.actor_role ?? ""] ?? "Someone";
  const what = e.action.replace(/[._]/g, " ");
  return e.outcome === "denied" ? `${who} was refused: ${what}` : `${who}: ${what}`;
}

export function SharingCenter({ patientId, api }: SharingCenterProps) {
  const {
    grants,
    history,
    invitations,
    retryGrants,
    retryHistory,
    retryInvitations,
    revoke,
    invite,
    cancelInvitation,
  } = useSharing(api, patientId);

  /** Invites, then adds a receipt for the consent given. The receipt never blocks the invitation. */
  async function inviteAndSign(body: CaregiverInvitationCreate) {
    const created = await invite(body);
    const inv = created.invitation;
    void recordTrustedAction({
      kind: "consent.granted",
      actor: "patient",
      subjectId: inv.id,
      payload: {
        invitation_id: inv.id,
        patient_id: inv.patient_id,
        requested_actions: [...inv.requested_actions].sort().join(","),
        requested_categories: [...inv.requested_categories].sort().join(","),
        valid_until: inv.valid_until,
        decision: "granted",
      },
    });
    return created;
  }

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Sharing"
        title="Who can help you"
        description="Give a family member or friend limited access from their own account. You choose what they see, for how long, and you can remove it at any time."
        aside={api.isMock ? <DataSourceTag /> : undefined}
      />

      <div className="grid gap-6 lg:grid-cols-12 lg:gap-8">
        <div className="space-y-8 lg:col-span-7">
          <section aria-labelledby="caregivers-heading" className="space-y-4">
            <h2 id="caregivers-heading" className={`${SECTION_HEADING} border-b border-stone-200/80 pb-3`}>
              Caregivers with access
            </h2>

            {grants.status === "loading" && <LoadingBlock label="Loading who has access…" rows={2} />}
            {grants.status === "error" && <ErrorBlock error={grants.error} onRetry={retryGrants} />}

            {grants.status === "ready" && (() => {
              const active = grants.data.filter((g) => g.status === "active");
              const past = grants.data.filter((g) => g.status !== "active");
              return (
                <>
                  {active.length === 0 ? (
                    <EmptyState icon={<Users />} title="No caregiver has access to your record.">
                      Invite someone below if you would like help with appointments or care tasks. Your doctors are not listed here: they reach your record through your care team.
                    </EmptyState>
                  ) : (
                    <ul aria-label="Active caregivers" className="space-y-3">
                      {active.map((g) => (
                        <li key={g.id}>
                          <GrantCard grant={g} onRevoke={revoke} />
                        </li>
                      ))}
                    </ul>
                  )}
                  {past.length > 0 && (
                    <details className="group">
                      <summary
                        className={`flex cursor-pointer list-none items-center gap-2 rounded-md text-sm font-medium text-stone-600 hover:text-stone-900 [&::-webkit-details-marker]:hidden ${FOCUS}`}
                      >
                        Ended or removed ({past.length})
                        <ChevronDown aria-hidden="true" className="h-4 w-4 text-stone-400 transition-transform group-open:rotate-180" />
                      </summary>
                      <ul aria-label="Past caregivers" className="mt-3 space-y-3">
                        {past.map((g) => (
                          <li key={g.id}>
                            <GrantCard grant={g} />
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </>
              );
            })()}
          </section>

          {invitations.status === "error" && <ErrorBlock error={invitations.error} onRetry={retryInvitations} />}
          {invitations.status === "ready" && invitations.data.length > 0 && (
            <section aria-labelledby="invitations-heading" className="space-y-3">
              <h2 id="invitations-heading" className="text-sm font-semibold text-stone-700">
                Waiting to be accepted
              </h2>
              <ul className="space-y-2">
                {invitations.data.map((inv) => (
                  <PendingInvitation key={inv.id} invitation={inv} onCancel={cancelInvitation} />
                ))}
              </ul>
            </section>
          )}

          <InviteCaregiverForm onInvite={inviteAndSign} />
        </div>

        <aside className="lg:col-span-5">
          <Panel id="access-history" eyebrow="Transparency" title="Recent access to your record">
            <p className="mb-4 text-xs text-stone-500">Your own visits are not listed.</p>
            {history.status === "loading" && (
              <p role="status" className="text-sm text-stone-500">
                Loading recent access…
              </p>
            )}
            {history.status === "error" && <ErrorBlock error={history.error} onRetry={retryHistory} />}
            {history.status === "ready" &&
              (history.data.length === 0 ? (
                <p className="text-sm text-stone-600">Nobody else has opened your record recently.</p>
              ) : (
                <ol aria-label="Recent access by other people" className="space-y-3">
                  {history.data.map((e) => (
                    <li key={e.id} className="flex gap-3 text-sm">
                      <span
                        aria-hidden="true"
                        className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${e.outcome === "denied" ? "bg-rose-400" : "bg-stone-300"}`}
                      />
                      <div>
                        <p className="text-stone-800">{describeEvent(e)}</p>
                        <p className="text-xs text-stone-500">
                          <time dateTime={e.created_at}>{formatDateTime(e.created_at)}</time>
                        </p>
                      </div>
                    </li>
                  ))}
                </ol>
              ))}
          </Panel>
          <IntegrityLog className="mt-6" />
        </aside>
      </div>
    </div>
  );
}

function PendingInvitation({
  invitation,
  onCancel,
}: {
  invitation: CaregiverInvitationDTO;
  onCancel: (invitationId: string) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleCancel() {
    setBusy(true);
    setError(null);
    try {
      await onCancel(invitation.id);
    } catch (err) {
      setError(describeApiError(err).message);
      setBusy(false);
    }
  }

  return (
    <li className="flex items-start gap-3 rounded-lg border border-dashed border-stone-300 bg-white/70 px-4 py-3 text-sm">
      <Mail aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-stone-400" />
      <div className="min-w-0 grow">
        <p className="break-words font-medium text-stone-900">{invitation.invited_contact}</p>
        <p className="text-xs text-stone-500">
          Code works until {formatDateOnly(invitation.expires_at)} ·{" "}
          {invitation.valid_until && `access until ${formatDateOnly(invitation.valid_until)} · `}
          {describeActions(invitation.requested_actions).join(", ")}
        </p>
        <RecordTrustSeal subjectId={invitation.id} className="mt-1.5" />
        {error && (
          <p role="alert" className="mt-1 text-xs text-rose-700">
            {error}
          </p>
        )}
      </div>
      <Button
        variant="secondary"
        size="sm"
        disabled={busy}
        aria-label={`Cancel the invitation for ${invitation.invited_contact}`}
        onClick={handleCancel}
      >
        {busy ? "Cancelling…" : "Cancel"}
      </Button>
    </li>
  );
}

function ErrorBlock({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const view = describeApiError(error);
  return (
    <Alert tone={view.tone} title={view.title}>
      <p>{view.message}</p>
      <Button variant="secondary" size="sm" className="mt-3" onClick={onRetry}>
        Try again
      </Button>
    </Alert>
  );
}
