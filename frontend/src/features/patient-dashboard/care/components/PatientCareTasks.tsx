"use client";

import React from "react";
import { CalendarDays, ChevronDown, ListChecks } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import { describeApiError } from "@/features/patient-dashboard/errors";
import {
  DataSourceTag,
  EmptyState,
  LoadingBlock,
  PageHeader,
  Panel,
} from "@/features/patient-dashboard/components/workspace/primitives";
import { DISPLAY, FOCUS } from "@/features/patient-dashboard/components/workspace/tokens";
import type { CareApi } from "@/features/patient-dashboard/care/api";
import { isOpenTask, sortOpenTasks } from "@/features/patient-dashboard/care/format";
import { useAppointments, useCareTasks } from "@/features/patient-dashboard/care/hooks";
import { AppointmentItem } from "@/features/patient-dashboard/care/components/AppointmentItem";
import { CareTaskItem } from "@/features/patient-dashboard/care/components/CareTaskItem";

export interface PatientCareTasksProps {
  patientId: string;
  api: CareApi;
  /** Injected in tests so relative dates are stable. */
  now?: Date;
}

const SECTION_HEADING = `${DISPLAY} text-xl font-medium leading-tight text-stone-900`;

export function PatientCareTasks({ patientId, api, now }: PatientCareTasksProps) {
  const tasks = useCareTasks(api, patientId);
  const appointments = useAppointments(api, patientId, true);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Care plan"
        title="Your care tasks"
        description="Tests, visits and other steps your care team has planned with you. Let them know when something is done; only they can change or cancel a task."
        aside={api.isMock ? <DataSourceTag /> : undefined}
      />

      <div className="grid gap-6 lg:grid-cols-12 lg:gap-8">
        <div className="space-y-8 lg:col-span-7 xl:col-span-8">
          {tasks.state.status === "loading" && <LoadingBlock label="Loading your care tasks…" rows={3} />}

          {tasks.state.status === "error" && <ErrorBlock error={tasks.state.error} onRetry={tasks.retry} />}

          {tasks.state.status === "ready" && (() => {
            const all = tasks.state.data;
            const open = sortOpenTasks(all.filter(isOpenTask));
            const done = all
              .filter((t) => !isOpenTask(t))
              .sort((a, b) => (b.status_changed_at ?? "").localeCompare(a.status_changed_at ?? ""));
            const unknownCount = open.filter((t) => t.status === "status_unknown").length;

            if (all.length === 0) {
              return (
                <EmptyState icon={<ListChecks />} title="You have no care tasks.">
                  When your care team plans a test or a visit with you, it will appear here.
                </EmptyState>
              );
            }

            return (
              <>
                <section aria-labelledby="open-tasks-heading" className="space-y-4">
                  <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-stone-200/80 pb-3">
                    <h2 id="open-tasks-heading" className={SECTION_HEADING}>
                      To do ({open.length})
                    </h2>
                    {unknownCount > 0 && (
                      <p className="text-xs font-medium text-amber-900">
                        {unknownCount === 1 ? "1 task needs" : `${unknownCount} tasks need`} confirming
                      </p>
                    )}
                  </div>
                  {open.length === 0 ? (
                    <p className="text-sm text-stone-600">Nothing to do right now.</p>
                  ) : (
                    <ul aria-label="Open care tasks" className="space-y-3">
                      {open.map((t) => (
                        <li key={t.id}>
                          <CareTaskItem task={t} onUpdate={tasks.update} now={now} />
                        </li>
                      ))}
                    </ul>
                  )}
                </section>

                {done.length > 0 && (
                  <details className="group">
                    <summary
                      className={`flex cursor-pointer list-none items-center gap-2 rounded-md text-sm font-medium text-stone-600 hover:text-stone-900 [&::-webkit-details-marker]:hidden ${FOCUS}`}
                    >
                      Done and cancelled ({done.length})
                      <ChevronDown
                        aria-hidden="true"
                        className="h-4 w-4 text-stone-400 transition-transform duration-150 group-open:rotate-180"
                      />
                    </summary>
                    <ul aria-label="Finished care tasks" className="mt-3 space-y-3">
                      {done.map((t) => (
                        <li key={t.id}>
                          <CareTaskItem task={t} now={now} />
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </>
            );
          })()}
        </div>

        <aside className="lg:col-span-5 xl:col-span-4">
          <Panel id="appointments" eyebrow="Coming up" title="Appointments">
            {appointments.state.status === "loading" && (
              <p role="status" className="text-sm text-stone-500">
                Loading appointments…
              </p>
            )}
            {appointments.state.status === "error" && (
              <ErrorBlock error={appointments.state.error} onRetry={appointments.retry} />
            )}
            {appointments.state.status === "ready" &&
              (appointments.state.data.length === 0 ? (
                <EmptyState icon={<CalendarDays />} title="No upcoming appointments." />
              ) : (
                <ul aria-label="Upcoming appointments" className="space-y-5">
                  {appointments.state.data.map((a) => (
                    <li key={a.id}>
                      <AppointmentItem appointment={a} now={now} />
                    </li>
                  ))}
                </ul>
              ))}
          </Panel>
        </aside>
      </div>
    </div>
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
