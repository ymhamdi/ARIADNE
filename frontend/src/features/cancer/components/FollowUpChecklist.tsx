import React from "react";
import { Badge } from "@/components/ui";
import { followUpState, formatDate } from "@/features/cancer/components/format";
import type { OncologyFollowUpDTO } from "@/features/cancer/types";

export function FollowUpChecklist({ followUps }: { followUps: OncologyFollowUpDTO[] }) {
  const ordered = [...followUps].sort((a, b) => a.due_date.localeCompare(b.due_date));
  return (
    <section aria-labelledby="cancer-followups-heading" className="space-y-3">
      <h3 id="cancer-followups-heading" className="text-sm font-semibold text-slate-900">
        Follow-up checklist
      </h3>
      {ordered.length === 0 ? (
        <p className="text-sm text-slate-600">No oncology follow-ups scheduled.</p>
      ) : (
        <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
          {ordered.map((followUp) => {
            const state = followUpState(followUp);
            return (
              <li key={followUp.id} className="flex flex-wrap items-start justify-between gap-2 p-3">
                <div>
                  <p className="text-sm font-medium text-slate-900">Review due {formatDate(followUp.due_date)}</p>
                  {followUp.requested_tests.length > 0 && (
                    <p className="mt-0.5 text-sm text-slate-600">
                      Requested: {followUp.requested_tests.join(", ")}
                    </p>
                  )}
                </div>
                <Badge tone={state.tone}>{state.label}</Badge>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
