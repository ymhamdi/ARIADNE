"use client";

import React, { useState } from "react";
import { HeartHandshake } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import {
  DataSourceTag,
  EmptyState,
  FOCUS,
  LoadingBlock,
  PageHeader,
  describeApiError,
  type CareApi,
} from "@/features/patient-dashboard";
import type { CaregiverPortalApi } from "@/features/caregiver-access/api";
import { useCaregiverLinks } from "@/features/caregiver-access/hooks";
import { AcceptInvitationForm } from "@/features/caregiver-access/components/AcceptInvitationForm";
import { PatientSupportView } from "@/features/caregiver-access/components/PatientSupportView";

export interface CaregiverHomeProps {
  portalApi: CaregiverPortalApi;
  careApi: CareApi;
  now?: Date;
}

export function CaregiverHome({ portalApi, careApi, now }: CaregiverHomeProps) {
  const { state, retry } = useCaregiverLinks(portalApi);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Caregiver"
        title="People you help"
        description="You see only what each person chose to share with you, for as long as they allow it."
        aside={portalApi.isMock ? <DataSourceTag /> : undefined}
      />

      {state.status === "loading" && (
        <LoadingBlock label="Loading the people you help…" rows={2} />
      )}

      {state.status === "error" && (() => {
        const view = describeApiError(state.error);
        return (
          <Alert tone={view.tone} title={view.title}>
            <p>{view.message}</p>
            <Button variant="secondary" size="sm" className="mt-3" onClick={retry}>
              Try again
            </Button>
          </Alert>
        );
      })()}

      {state.status === "ready" && (() => {
        const links = state.data;
        if (links.length === 0) {
          return (
            <EmptyState icon={<HeartHandshake />} title="Nobody has shared access with you yet.">
              Ask them for the invitation code from their Sharing page, then enter it below.
            </EmptyState>
          );
        }
        const current = links.find((l) => l.grant_id === selectedId) ?? links[0];
        return (
          <>
            {links.length > 1 && (
              <div role="group" aria-label="Choose a person" className="flex flex-wrap gap-2">
                {links.map((l) => (
                  <button
                    key={l.grant_id}
                    type="button"
                    aria-pressed={l.grant_id === current.grant_id}
                    onClick={() => setSelectedId(l.grant_id)}
                    className={`rounded-full border px-3.5 py-1.5 text-sm font-medium ${FOCUS} ${
                      l.grant_id === current.grant_id
                        ? "border-brand-600 bg-brand-50 text-brand-700"
                        : "border-stone-200 bg-white text-stone-600 hover:text-stone-900"
                    }`}
                  >
                    {l.patient_display_name}
                  </button>
                ))}
              </div>
            )}
            <PatientSupportView key={current.grant_id} link={current} careApi={careApi} now={now} />
          </>
        );
      })()}

      <AcceptInvitationForm
        onAccept={async (code) => {
          await portalApi.acceptInvitation(code);
          retry();
        }}
      />
    </div>
  );
}
