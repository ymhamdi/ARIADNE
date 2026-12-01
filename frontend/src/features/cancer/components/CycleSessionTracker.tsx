import React from "react";
import { Badge } from "@/components/ui";
import { CYCLE_STATUS, SESSION_STATUS, formatDate, formatDateTime } from "@/features/cancer/components/format";
import type { TreatmentPlanDTO, TreatmentSessionDTO } from "@/features/cancer/types";

interface CycleSessionTrackerProps {
  plans: TreatmentPlanDTO[];
  sessions: TreatmentSessionDTO[];
}

export function CycleSessionTracker({ plans, sessions }: CycleSessionTrackerProps) {
  const cycles = plans.flatMap((plan) => plan.cycles);
  const sessionsByCycle = new Map<string, TreatmentSessionDTO[]>();
  for (const session of [...sessions].sort((a, b) => a.scheduled_at.localeCompare(b.scheduled_at))) {
    sessionsByCycle.set(session.cycle_id, [...(sessionsByCycle.get(session.cycle_id) ?? []), session]);
  }

  return (
    <section aria-labelledby="cancer-cycles-heading" className="space-y-3">
      <h3 id="cancer-cycles-heading" className="text-sm font-semibold text-slate-900">
        Cycles &amp; sessions
      </h3>
      {cycles.length === 0 ? (
        <p className="text-sm text-slate-600">No treatment cycles recorded yet.</p>
      ) : (
        <ol className="space-y-2">
          {cycles.map((cycle) => {
            const meta = CYCLE_STATUS[cycle.status];
            const cycleSessions = sessionsByCycle.get(cycle.id) ?? [];
            return (
              <li
                key={cycle.id}
                aria-label={`Cycle ${cycle.cycle_number}`}
                className="rounded-lg border border-slate-200 p-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-slate-900">
                    Cycle {cycle.cycle_number}
                    <span className="ml-2 font-normal text-slate-500">
                      planned start {formatDate(cycle.planned_start_date)}
                    </span>
                  </p>
                  <Badge tone={meta.tone}>{meta.label}</Badge>
                </div>
                {cycleSessions.length > 0 && (
                  <ul className="mt-2 space-y-1 border-t border-slate-100 pt-2">
                    {cycleSessions.map((session) => {
                      const sMeta = SESSION_STATUS[session.status];
                      return (
                        <li key={session.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                          <span className="text-slate-700">
                            Session {formatDateTime(session.scheduled_at)}
                            {session.actual_at && (
                              <span className="text-slate-500"> · done {formatDateTime(session.actual_at)}</span>
                            )}
                          </span>
                          <Badge tone={sMeta.tone}>{sMeta.label}</Badge>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
