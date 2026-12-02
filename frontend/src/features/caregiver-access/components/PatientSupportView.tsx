"use client";

import React from "react";
import { CalendarDays, Check, Lock, ShieldOff } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import {
  AppointmentItem,
  CareTaskItem,
  DISPLAY,
  EmptyState,
  Panel,
  describeApiError,
  formatDateOnly,
  isOpenTask,
  sortOpenTasks,
  useAppointments,
  useCareTasks,
  type CareApi,
} from "@/features/patient-dashboard";
import { abilitiesOf, describeActions } from "@/features/caregiver-access/permissions";
import type { CaregiverPatientLinkDTO } from "@/features/caregiver-access/types";

function isAccessEnded(error: unknown): boolean {
  return error instanceof WaselCareApiError && error.code === "CONSENT_REVOKED_OR_EXPIRED";
}

/**
 * What one patient shared with the signed-in caregiver. A section renders only when the grant
 * includes both its action and its data category; the server enforces the same rule on its own.
 */
export function PatientSupportView({
  link,
  careApi,
  now,
}: {
  link: CaregiverPatientLinkDTO;
  careApi: CareApi;
  now?: Date;
}) {
  const can = abilitiesOf(link.permitted_actions, link.data_categories);

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-3 rounded-xl border border-stone-200/80 bg-white p-5 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-xs text-stone-500">You are helping</p>
          <h2 className={`${DISPLAY} text-2xl font-medium leading-tight text-stone-900`}>{link.patient_display_name}</h2>
          <p className="mt-1 text-xs text-stone-500">
            {link.valid_until ? `Shared with you until ${formatDateOnly(link.valid_until)}` : "Shared with you"}
          </p>
        </div>
        <div className="sm:max-w-xs">
          <p className="text-xs font-medium text-stone-600">They allowed you to</p>
          <ul aria-label="What you can do" className="mt-1 space-y-1">
            {describeActions(link.permitted_actions).map((label) => (
              <li key={label} className="flex items-center gap-2 text-sm text-stone-700">
                <Check aria-hidden="true" className="h-3.5 w-3.5 text-brand-600" />
                {label}
              </li>
            ))}
          </ul>
        </div>
      </header>

      <p className="flex items-start gap-2 text-[13px] leading-relaxed text-stone-500">
        <Lock aria-hidden="true" className="mt-0.5 h-3.5 w-3.5 shrink-0" />
        Everything else in their record, including medical history, documents and medicines, stays
        private.
      </p>

      {!can.appointments && !can.viewTasks && (
        <EmptyState icon={<Lock />} title="Nothing you can view here yet.">
          They have not shared appointments or care tasks with you.
        </EmptyState>
      )}

      <div className="grid gap-6 lg:grid-cols-12 lg:gap-8">
        {can.viewTasks && (
          <div className="lg:col-span-7">
            <SharedTasks patientId={link.patient_id} api={careApi} canManage={can.manageTasks} now={now} />
          </div>
        )}
        {can.appointments && (
          <div className={can.viewTasks ? "lg:col-span-5" : "lg:col-span-7"}>
            <SharedAppointments patientId={link.patient_id} api={careApi} now={now} />
          </div>
        )}
      </div>
    </div>
  );
}

function SharedTasks({ patientId, api, canManage, now }: { patientId: string; api: CareApi; canManage: boolean; now?: Date }) {
  const { state, update, retry } = useCareTasks(api, patientId);
  return (
    <Panel id="shared-tasks" eyebrow="Care plan" title="Care tasks">
      {!canManage && (
        <p className="mb-3 text-xs text-stone-500">You can see these tasks but not update them.</p>
      )}
      {state.status === "loading" && (
        <p role="status" className="text-sm text-stone-500">
          Loading care tasks…
        </p>
      )}
      {state.status === "error" && <LoadError error={state.error} onRetry={retry} />}
      {state.status === "ready" && (() => {
        const open = sortOpenTasks(state.data.filter(isOpenTask));
        if (open.length === 0) return <p className="text-sm text-stone-600">No open care tasks.</p>;
        return (
          <ul aria-label="Shared care tasks" className="space-y-3">
            {open.map((t) => (
              <li key={t.id}>
                <CareTaskItem task={t} onUpdate={canManage ? update : undefined} now={now} />
              </li>
            ))}
          </ul>
        );
      })()}
    </Panel>
  );
}

function SharedAppointments({ patientId, api, now }: { patientId: string; api: CareApi; now?: Date }) {
  const { state, retry } = useAppointments(api, patientId, true);
  return (
    <Panel id="shared-appointments" eyebrow="Coming up" title="Appointments">
      {state.status === "loading" && (
        <p role="status" className="text-sm text-stone-500">
          Loading appointments…
        </p>
      )}
      {state.status === "error" && <LoadError error={state.error} onRetry={retry} />}
      {state.status === "ready" &&
        (state.data.length === 0 ? (
          <EmptyState icon={<CalendarDays />} title="No upcoming appointments." />
        ) : (
          <ul aria-label="Shared appointments" className="space-y-5">
            {state.data.map((a) => (
              <li key={a.id}>
                <AppointmentItem appointment={a} now={now} />
              </li>
            ))}
          </ul>
        ))}
    </Panel>
  );
}

function LoadError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  if (isAccessEnded(error)) {
    return (
      <div className="flex gap-3 rounded-lg border border-stone-200 bg-stone-50 p-4 text-sm text-stone-700">
        <ShieldOff aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-stone-500" />
        <p>
          <span className="font-medium text-stone-900">Your access has ended.</span> The person you
          were helping removed it, or it reached its end date.
        </p>
      </div>
    );
  }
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
