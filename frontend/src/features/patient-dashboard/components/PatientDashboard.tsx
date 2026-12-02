"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import type { PatientCoreApi } from "@/features/patient-dashboard/api";
import { describeApiError } from "@/features/patient-dashboard/errors";
import {
  AllergiesCard,
  ConditionsCard,
  ObservationsCard,
  ProfileCard,
} from "@/features/patient-dashboard/components/SummaryCards";
import {
  DataSourceTag,
  LoadingBlock,
  PageHeader,
} from "@/features/patient-dashboard/components/workspace/primitives";
import { DISPLAY, LINK } from "@/features/patient-dashboard/components/workspace/tokens";
import type { PatientSummaryDTO } from "@/features/patient-dashboard/types";

export interface PatientDashboardProps {
  patientId: string;
  api: PatientCoreApi;
  /** Optional slot, e.g. the timeline feature's recent activity, composed by the route page. */
  recentActivity?: React.ReactNode;
  /** Optional slot for upcoming appointments and care tasks, shown at the top of the side column. */
  upcoming?: React.ReactNode;
}

type LoadState =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "ready"; summary: PatientSummaryDTO };

const TODAY = new Intl.DateTimeFormat("en-GB", {
  weekday: "long",
  day: "numeric",
  month: "long",
  timeZone: "Africa/Tunis",
});

function greeting(now: Date): string {
  const hour = Number(
    new Intl.DateTimeFormat("en-GB", { hour: "numeric", hourCycle: "h23", timeZone: "Africa/Tunis" }).format(now),
  );
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

function countAwaitingReview(summary: PatientSummaryDTO): number {
  return [...summary.allergies, ...summary.conditions, ...summary.recent_observations].filter(
    (item) => item.provenance.verification_status === "ai_extracted",
  ).length;
}

/** The page's primary focus: what, if anything, needs the patient's attention. */
function ReviewCallout({ count }: { count: number }) {
  if (count === 0) {
    return (
      <div className="flex items-center gap-3 rounded-xl border border-brand-100 bg-brand-50/60 px-5 py-4">
        <ShieldCheck aria-hidden="true" className="h-5 w-5 shrink-0 text-brand-600" strokeWidth={1.75} />
        <p className="text-sm text-brand-700">
          Nothing is waiting for your review. Every item below shows where it came from.
        </p>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-4 rounded-xl border border-amber-200 bg-[#FCF6E8] px-5 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
      <div className="flex items-start gap-4">
        <span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white text-amber-600 shadow-sm">
          <Sparkles className="h-5 w-5" strokeWidth={1.75} />
        </span>
        <div>
          <p className={`${DISPLAY} text-xl font-medium leading-snug text-stone-900`}>
            {count === 1
              ? "1 detail from your documents needs your review"
              : `${count} details from your documents need your review`}
          </p>
          <p className="mt-1 text-sm text-stone-600">
            They were read automatically and are not part of your confirmed record until you check
            them.
          </p>
        </div>
      </div>
      <Link href="/patient/documents" className={`inline-flex shrink-0 items-center gap-1.5 text-sm ${LINK}`}>
        Go to documents
        <ArrowRight aria-hidden="true" className="h-4 w-4" />
      </Link>
    </div>
  );
}

export function PatientDashboard({ patientId, api, recentActivity, upcoming }: PatientDashboardProps) {
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [now] = useState(() => new Date());

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    api.getSummary(patientId).then(
      (summary) => {
        if (!cancelled) setState({ status: "ready", summary });
      },
      (error: unknown) => {
        if (!cancelled) setState({ status: "error", error });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [api, patientId, attempt]);

  const firstName = state.status === "ready" ? state.summary.profile?.first_name : undefined;

  return (
    <div className="space-y-8 sm:space-y-10">
      <PageHeader
        eyebrow={TODAY.format(now)}
        title={firstName ? `${greeting(now)}, ${firstName}` : "Your health overview"}
        description="Your health record in one place. Every detail shows where it came from and who confirmed it."
        aside={api.isMock ? <DataSourceTag /> : undefined}
      />

      {state.status === "loading" && <LoadingBlock label="Loading your health summary…" rows={3} />}

      {state.status === "error" && <LoadError error={state.error} onRetry={() => setAttempt((n) => n + 1)} />}

      {state.status === "ready" && (
        <>
          <ReviewCallout count={countAwaitingReview(state.summary)} />
          <div className="grid gap-6 lg:grid-cols-12 lg:gap-8">
            <div className="space-y-6 lg:col-span-7 xl:col-span-8">
              <AllergiesCard allergies={state.summary.allergies} />
              <ConditionsCard conditions={state.summary.conditions} />
              {recentActivity}
            </div>
            <div className="space-y-6 lg:col-span-5 xl:col-span-4">
              {upcoming}
              <ProfileCard
                patient={state.summary.patient}
                profile={state.summary.profile}
                identifiers={state.summary.identifiers}
              />
              <ObservationsCard observations={state.summary.recent_observations} />
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function LoadError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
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
