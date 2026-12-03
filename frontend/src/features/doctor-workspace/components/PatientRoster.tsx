"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Alert, Badge, Card } from "@/components/ui";
import { formatDate, formatDateTime } from "@/features/care-coordination";
import type { DoctorWorkspaceApi } from "@/features/doctor-workspace/api";
import { apiErrorMessage } from "@/features/doctor-workspace/components/errors";
import type { DoctorRosterDTO } from "@/features/doctor-workspace/types";

export interface PatientRosterProps {
  api: DoctorWorkspaceApi;
  /** Builds the link to a patient's brief page. */
  hrefFor?: (patientId: string) => string;
  /** Increment to force a roster reload after adding a patient. */
  refreshKey?: number;
}

const ROLE_LABELS: Record<string, string> = {
  attending_clinician: "Attending clinician",
  consultant: "Consultant",
  general_practitioner: "General practitioner",
  primary_clinician: "Primary clinician",
  primary_physician: "Primary physician",
  oncologist: "Oncologist",
  endocrinologist: "Endocrinologist",
  shared_by_patient: "Shared by the patient",
};

export function PatientRoster({
  api,
  hrefFor = (id) => `/doctor/patients/${encodeURIComponent(id)}`,
  refreshKey = 0,
}: PatientRosterProps) {
  const [roster, setRoster] = useState<DoctorRosterDTO | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api
      .getRoster()
      .then((r) => alive && setRoster(r))
      .catch((err) => alive && setError(apiErrorMessage(err, "The roster could not be loaded.")));
    return () => {
      alive = false;
    };
  }, [api, refreshKey]);

  const isMock = api.isMock || (roster?.mock_sections.length ?? 0) > 0;

  return (
    <Card
      title="My patients"
      subtitle="Patients linked to you in this organization through a care team or a patient's share."
      action={isMock ? <Badge tone="warning">Synthetic demo data</Badge> : undefined}
    >
      {error && <Alert tone="danger">{error}</Alert>}
      {!error && roster === null && (
        <p className="text-sm text-slate-500" aria-live="polite">
          Loading patients…
        </p>
      )}
      {roster && roster.items.length === 0 && (
        <p className="text-sm text-slate-500">No patients are linked to you in this organization.</p>
      )}
      {roster && roster.items.length > 0 && (
        <ul aria-label="Patient roster" className="divide-y divide-slate-100">
          {roster.items.map((item) => (
            <li key={item.patient_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div>
                <Link
                  href={hrefFor(item.patient_id)}
                  className="text-sm font-semibold text-brand-700 hover:underline"
                >
                  {item.display_name ?? "Patient (profile not shared)"}
                </Link>
                <p className="text-xs text-slate-500">
                  {ROLE_LABELS[item.relationship_role] ?? item.relationship_role.replace(/_/g, " ")}
                  {item.date_of_birth ? ` · born ${formatDate(item.date_of_birth)}` : ""}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs">
                {(item.tasks_needing_confirmation ?? 0) > 0 && (
                  <Badge tone="warning">
                    {item.tasks_needing_confirmation} follow-up
                    {item.tasks_needing_confirmation === 1 ? "" : "s"} to confirm
                  </Badge>
                )}
                {item.open_task_count !== null && (
                  <Badge tone="info">
                    {item.open_task_count} open task{item.open_task_count === 1 ? "" : "s"}
                  </Badge>
                )}
                {item.next_appointment_at && (
                  <span className="text-slate-600">Next visit {formatDateTime(item.next_appointment_at)}</span>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
