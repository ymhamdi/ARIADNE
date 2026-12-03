import React from "react";
import { Badge, ProvenanceBadge } from "@/components/ui";
import { PLAN_STATUS, formatDate } from "@/features/cancer/components/format";
import type { CancerProfileDTO, TreatmentPlanDTO } from "@/features/cancer/types";

interface TreatmentJourneyProps {
  profile: CancerProfileDTO | null;
  plans: TreatmentPlanDTO[];
  showClinicalRefs: boolean;
}

function Field({ label, value }: { label: string; value: string | null }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-900">{value || "Not recorded"}</dd>
    </div>
  );
}

export function TreatmentJourney({ profile, plans, showClinicalRefs }: TreatmentJourneyProps) {
  return (
    <section aria-labelledby="cancer-journey-heading" className="space-y-4">
      <h3 id="cancer-journey-heading" className="text-sm font-semibold text-slate-900">
        Treatment journey
      </h3>

      {profile ? (
        <div className="rounded-lg border border-slate-200 p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <p className="font-medium text-slate-900">{profile.diagnosis_label}</p>
            <ProvenanceBadge status={profile.verification_status} />
          </div>
          <dl className="grid gap-3 sm:grid-cols-3">
            <Field label="Diagnosed" value={formatDate(profile.diagnosis_date)} />
            <Field label="Stage summary" value={profile.stage_summary} />
            <Field label="Oncology team" value={profile.oncology_team_summary} />
          </dl>
        </div>
      ) : (
        <p className="rounded-lg border border-dashed border-slate-300 p-4 text-sm text-slate-600">
          Oncology profile pending — not yet recorded by the oncology team.
        </p>
      )}

      {plans.length === 0 ? (
        <p className="text-sm text-slate-600">No treatment plan has been recorded yet.</p>
      ) : (
        <ul className="space-y-3">
          {plans.map((plan) => {
            const completed = plan.cycles.filter((c) => c.status === "completed").length;
            const status = PLAN_STATUS[plan.status];
            return (
              <li key={plan.id} className="rounded-lg border border-slate-200 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium text-slate-900">{plan.regimen_name}</p>
                  <div className="flex flex-wrap gap-2">
                    <Badge tone={status.tone}>{status.label}</Badge>
                    <ProvenanceBadge status={plan.verification_status} />
                  </div>
                </div>
                <p className="mt-1 text-sm text-slate-600">
                  {completed} of {plan.planned_cycles} planned cycles completed
                  {plan.start_date ? ` · started ${formatDate(plan.start_date)}` : ""}
                </p>
                {showClinicalRefs && plan.protocol_ref && (
                  <p className="mt-1 text-xs text-slate-500">Protocol reference: {plan.protocol_ref}</p>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
