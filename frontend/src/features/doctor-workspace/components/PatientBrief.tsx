import React from "react";
import { Alert, Badge, Card, ProvenanceBadge } from "@/components/ui";
import { TaskStatusBadge, formatDate, formatDateTime } from "@/features/care-coordination";
import type { BriefSection, DoctorPatientBriefDTO } from "@/features/doctor-workspace/types";
import type { ConditionSlotProps } from "@/lib/types/contracts";

const SECTION_LABELS: Record<BriefSection, string> = {
  profile: "Profile",
  allergies: "Allergies",
  active_medications: "Active medications",
  recent_timeline: "Recent timeline",
  condition_cases: "Condition records",
  care_tasks: "Care tasks",
  upcoming_appointments: "Appointments",
};

function ageFrom(dateOfBirth: string | null, now: Date): number | null {
  if (!dateOfBirth) return null;
  const dob = new Date(`${dateOfBirth}T00:00:00Z`);
  let age = now.getUTCFullYear() - dob.getUTCFullYear();
  const beforeBirthday =
    now.getUTCMonth() < dob.getUTCMonth() ||
    (now.getUTCMonth() === dob.getUTCMonth() && now.getUTCDate() < dob.getUTCDate());
  if (beforeBirthday) age -= 1;
  return age;
}

export interface PatientBriefProps {
  brief: DoctorPatientBriefDTO;
  /**
   * Renders one condition panel. The doctor workspace passes Member 1's `<ConditionSlotPanel />`;
   * without it (e.g. a standalone brief) the brief shows a neutral placeholder card per case.
   */
  renderConditionSlot?: (props: ConditionSlotProps) => React.ReactNode;
  now?: Date;
}

export function PatientBrief({ brief, renderConditionSlot, now = new Date() }: PatientBriefProps) {
  const { profile } = brief;
  const age = ageFrom(profile?.date_of_birth ?? null, now);
  const mock = brief.mock_sections;

  return (
    <div className="space-y-4">
      <Card
        title={profile?.display_name ?? "Patient (profile not shared)"}
        subtitle={
          profile
            ? [age !== null ? `${age} y` : null, profile.sex, profile.city].filter(Boolean).join(" · ")
            : undefined
        }
        action={mock.length > 0 ? <Badge tone="warning">Contains synthetic demo data</Badge> : undefined}
      >
        {brief.withheld_sections.length > 0 && (
          <Alert tone="info" title="Not shared with you">
            {brief.withheld_sections.map((s) => SECTION_LABELS[s]).join(", ")}. These are outside your
            care relationship or the patient&apos;s consent, so they are not loaded at all.
          </Alert>
        )}
        {mock.length > 0 && (
          <p className="mt-2 text-xs text-amber-800">
            Demo sources (not yet connected to the real modules):{" "}
            {mock.map((s) => SECTION_LABELS[s]).join(", ")}.
          </p>
        )}
      </Card>

      {brief.tasks_needing_confirmation && brief.tasks_needing_confirmation.length > 0 && (
        <Alert tone="warning" title="Follow-ups with unknown status">
          <ul aria-label="Follow-ups needing confirmation" className="mt-1 list-disc pl-5">
            {brief.tasks_needing_confirmation.map((t) => (
              <li key={t.id}>
                {t.title} (was due {formatDate(t.due_at)}) — no outcome recorded yet.
              </li>
            ))}
          </ul>
        </Alert>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {brief.allergies !== null && (
          <Card title="Allergies">
            {brief.allergies.length === 0 ? (
              <p className="text-sm text-slate-500">No allergies recorded.</p>
            ) : (
              <ul aria-label="Allergies" className="space-y-2">
                {brief.allergies.map((a) => (
                  <li key={a.substance} className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm">
                      <strong>{a.substance}</strong>
                      {a.reaction ? ` — ${a.reaction}` : ""}
                      {a.severity ? ` (${a.severity === "unknown" ? "severity not recorded" : a.severity})` : ""}
                    </span>
                    <ProvenanceBadge status={a.verification_status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}

        {brief.active_medications !== null && (
          <Card title="Active medications">
            {brief.active_medications.length === 0 ? (
              <p className="text-sm text-slate-500">No active medications recorded.</p>
            ) : (
              <ul aria-label="Active medications" className="space-y-2">
                {brief.active_medications.map((m) => (
                  <li key={m.medication_id} className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm">
                      <strong>{m.name}</strong>
                      {m.dose_text ? ` — ${m.dose_text}` : ""}
                    </span>
                    <ProvenanceBadge status={m.verification_status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}

        {brief.recent_timeline !== null && (
          <Card title="Recent timeline">
            {brief.recent_timeline.length === 0 ? (
              <p className="text-sm text-slate-500">Nothing recent in your scope.</p>
            ) : (
              <ol aria-label="Recent timeline" className="space-y-2">
                {brief.recent_timeline.map((item) => (
                  <li key={`${item.occurred_at}-${item.title}`} className="text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span>{item.title}</span>
                      <ProvenanceBadge status={item.verification_status} />
                    </div>
                    <p className="text-xs text-slate-500">{formatDateTime(item.occurred_at)}</p>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        )}

        {brief.upcoming_appointments !== null && (
          <Card title="Upcoming appointments">
            {brief.upcoming_appointments.length === 0 ? (
              <p className="text-sm text-slate-500">No upcoming appointments.</p>
            ) : (
              <ul aria-label="Upcoming appointments" className="space-y-1 text-sm">
                {brief.upcoming_appointments.map((a) => (
                  <li key={a.id}>
                    {formatDateTime(a.start_at)} · {a.channel === "telehealth" ? "Telehealth" : a.location}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}

        {brief.open_care_tasks !== null && (
          <Card title="Open care tasks">
            {brief.open_care_tasks.length === 0 ? (
              <p className="text-sm text-slate-500">No open care tasks.</p>
            ) : (
              <ul aria-label="Open care tasks" className="space-y-2">
                {brief.open_care_tasks.map((t) => (
                  <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                    <span>
                      {t.title} <span className="text-xs text-slate-500">· due {formatDate(t.due_at)}</span>
                    </span>
                    <TaskStatusBadge status={t.status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}
      </div>

      {brief.active_condition_cases.length > 0 && (
        <section aria-label="Condition records" className="space-y-3">
          {brief.active_condition_cases.map((c) => {
            const slot: ConditionSlotProps = {
              patientId: brief.patient_id,
              caseId: c.id,
              moduleType: c.module_type,
              viewerMode: "clinician",
              canEdit: true,
            };
            return (
              <React.Fragment key={c.id}>
                {renderConditionSlot ? (
                  renderConditionSlot(slot)
                ) : (
                  <Card
                    title={`${c.module_type === "cancer" ? "Oncology" : "Diabetes"} record`}
                    subtitle={`Status: ${c.status}`}
                  >
                    <p className="text-sm text-slate-600">
                      The detailed panel appears here once the shared condition slot is connected.
                    </p>
                  </Card>
                )}
              </React.Fragment>
            );
          })}
        </section>
      )}
    </div>
  );
}
