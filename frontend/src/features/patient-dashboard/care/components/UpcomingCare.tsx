"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { describeApiError } from "@/features/patient-dashboard/errors";
import { Panel } from "@/features/patient-dashboard/components/workspace/primitives";
import { LINK } from "@/features/patient-dashboard/components/workspace/tokens";
import type { CareApi } from "@/features/patient-dashboard/care/api";
import { dueLabel, isOpenTask, sortOpenTasks } from "@/features/patient-dashboard/care/format";
import { useAppointments, useCareTasks } from "@/features/patient-dashboard/care/hooks";
import { AppointmentItem } from "@/features/patient-dashboard/care/components/AppointmentItem";
import { TaskStatusPill } from "@/features/patient-dashboard/care/components/CareTaskItem";

/** Dashboard panel: the next appointment and the first few open care tasks. Read-only. */
export function UpcomingCare({ patientId, api, now }: { patientId: string; api: CareApi; now?: Date }) {
  const tasks = useCareTasks(api, patientId);
  const appointments = useAppointments(api, patientId, true);
  const loading = tasks.state.status === "loading" || appointments.state.status === "loading";

  return (
    <Panel
      id="upcoming-care"
      eyebrow="Coming up"
      title="Your care plan"
      action={
        <Link href="/patient/care-tasks" className={`inline-flex items-center gap-1 text-sm ${LINK}`}>
          All tasks
          <ArrowRight aria-hidden="true" className="h-3.5 w-3.5" />
        </Link>
      }
    >
      <div className="space-y-4">
        {loading && (
          <p role="status" className="text-sm text-stone-500">
            Loading your care plan…
          </p>
        )}

        {appointments.state.status === "ready" && appointments.state.data[0] && (
          <AppointmentItem appointment={appointments.state.data[0]} now={now} compact />
        )}

        {appointments.state.status === "error" && (
          <p className="text-sm text-stone-600">Appointments could not be loaded.</p>
        )}

        {tasks.state.status === "error" && (
          <p className="text-sm text-stone-600">
            <span className="font-medium text-stone-800">{describeApiError(tasks.state.error).title}.</span>{" "}
            Care tasks could not be loaded.{" "}
            <button type="button" onClick={tasks.retry} className={`text-sm ${LINK}`}>
              Try again
            </button>
          </p>
        )}

        {tasks.state.status === "ready" && (() => {
          const open = sortOpenTasks(tasks.state.data.filter(isOpenTask));
          if (open.length === 0) return <p className="text-sm text-stone-600">No open care tasks.</p>;
          return (
            <ul aria-label="Next care tasks" className="divide-y divide-stone-100 border-t border-stone-100">
              {open.slice(0, 3).map((t) => (
                <li key={t.id} className="flex items-start justify-between gap-3 py-2.5">
                  <div className="min-w-0">
                    <p className="text-sm font-medium leading-snug text-stone-900">{t.title}</p>
                    {t.due_at && <p className="text-xs text-stone-500">{dueLabel(t, now)}</p>}
                  </div>
                  <TaskStatusPill status={t.status} />
                </li>
              ))}
              {open.length > 3 && <li className="pt-2.5 text-xs text-stone-500">and {open.length - 3} more</li>}
            </ul>
          );
        })()}
      </div>
    </Panel>
  );
}
