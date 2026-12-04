import React from "react";
import { Phone } from "lucide-react";
import { Badge } from "@/components/ui";
import { formatDateOnly, formatDateTime } from "@/features/patient-dashboard/format";
import { RecordItem, RecordList } from "@/features/patient-dashboard/components/RecordList";
import { Panel } from "@/features/patient-dashboard/components/workspace/primitives";
import { DISPLAY, EYEBROW } from "@/features/patient-dashboard/components/workspace/tokens";
import type {
  AllergyDTO,
  ClinicalConditionDTO,
  ObservationDTO,
  PatientDTO,
  PatientIdentifierDTO,
  PatientProfileDTO,
} from "@/features/patient-dashboard/types";

/** Whole years between an ISO date of birth and today. */
export function ageFrom(dateOfBirth: string | null, now: Date = new Date()): number | null {
  if (!dateOfBirth) return null;
  const [y, m, d] = dateOfBirth.slice(0, 10).split("-").map(Number);
  if (!y || !m || !d) return null;
  let age = now.getUTCFullYear() - y;
  if (now.getUTCMonth() + 1 < m || (now.getUTCMonth() + 1 === m && now.getUTCDate() < d)) age -= 1;
  return age >= 0 ? age : null;
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-2.5">
      <dt className="text-sm text-stone-500">{label}</dt>
      <dd className="text-right text-sm font-medium text-stone-900">{children || "Not recorded"}</dd>
    </div>
  );
}

export function ProfileCard({
  patient,
  profile,
  identifiers,
}: {
  patient: PatientDTO;
  profile: PatientProfileDTO | null;
  identifiers: PatientIdentifierDTO[];
}) {
  const age = ageFrom(profile?.date_of_birth ?? null);
  return (
    <Panel
      id="profile"
      eyebrow="About you"
      title={profile ? `${profile.first_name} ${profile.last_name}` : "Your profile"}
      action={patient.profile_status === "provisional" ? <Badge tone="warning">Provisional record</Badge> : undefined}
    >
      {profile ? (
        <>
          <dl className="divide-y divide-stone-100">
            <Fact label="Patient ID">
              <code className="select-all font-mono text-xs text-stone-700">{patient.id}</code>
            </Fact>
            <Fact label="Born">
              <span>{formatDateOnly(profile.date_of_birth)}</span>
              {age !== null && <span className="ml-1.5 font-normal text-stone-500">· {age} years</span>}
            </Fact>
            <Fact label="Sex at birth">{profile.sex_at_birth}</Fact>
            <Fact label="Blood type">{profile.blood_type}</Fact>
            <Fact label="Preferred language">{profile.preferred_language?.toUpperCase()}</Fact>
            {identifiers.length > 0 && (
              <Fact label="Record numbers">{identifiers.map((i) => i.value).join(", ")}</Fact>
            )}
          </dl>
          <div className="mt-4 rounded-lg bg-stone-50 p-3.5">
            <p className={EYEBROW}>Emergency contact</p>
            {profile.emergency_contact_name ? (
              <div className="mt-1.5 flex items-center justify-between gap-3">
                <p className="text-sm font-medium text-stone-900">{profile.emergency_contact_name}</p>
                {profile.emergency_contact_phone && (
                  <span className="inline-flex items-center gap-1.5 text-sm text-stone-600">
                    <Phone aria-hidden="true" className="h-3.5 w-3.5" strokeWidth={1.75} />
                    {profile.emergency_contact_phone}
                  </span>
                )}
              </div>
            ) : (
              <p className="mt-1 text-sm text-stone-500">Not recorded</p>
            )}
          </div>
        </>
      ) : (
        <p className="text-sm text-stone-500">No profile details recorded yet.</p>
      )}
    </Panel>
  );
}

const SEVERITY_DOT: Record<string, string> = {
  severe: "bg-rose-500",
  moderate: "bg-amber-500",
  mild: "bg-stone-400",
};

function Severity({ severity }: { severity: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${SEVERITY_DOT[severity] ?? "bg-stone-400"}`} />
      {severity === "unknown" ? (
        "Severity not recorded"
      ) : (
        <span>
          <span className="capitalize">{severity}</span> reaction
        </span>
      )}
    </span>
  );
}

export function AllergiesCard({ allergies }: { allergies: AllergyDTO[] }) {
  return (
    <Panel id="allergies" eyebrow="Safety" title="Allergies">
      <RecordList
        label="allergies"
        items={allergies}
        emptyText="No allergies recorded."
        renderItem={(a) => (
          <RecordItem
            key={a.id}
            title={a.substance}
            detail={
              <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <Severity severity={a.severity} />
                {a.reaction && <span className="text-stone-500">{a.reaction}</span>}
              </span>
            }
            provenance={a.provenance}
          />
        )}
      />
    </Panel>
  );
}

export function ConditionsCard({ conditions }: { conditions: ClinicalConditionDTO[] }) {
  return (
    <Panel id="conditions" eyebrow="Medical history" title="Health conditions">
      <RecordList
        label="conditions"
        items={conditions}
        emptyText="No health conditions recorded."
        renderItem={(c) => (
          <RecordItem
            key={c.id}
            title={c.label}
            detail={[
              c.clinical_status.charAt(0).toUpperCase() + c.clinical_status.slice(1),
              c.onset_date ? `since ${formatDateOnly(c.onset_date)}` : null,
              c.icd_or_code ? `code ${c.icd_or_code}` : null,
            ]
              .filter(Boolean)
              .join(" · ")}
            provenance={c.provenance}
          />
        )}
      />
    </Panel>
  );
}

function observationValue(o: ObservationDTO): string {
  return o.value_numeric !== null ? String(o.value_numeric) : (o.value_text ?? "");
}

export function ObservationsCard({ observations }: { observations: ObservationDTO[] }) {
  return (
    <Panel id="measurements" eyebrow="Latest" title="Measurements">
      <RecordList
        label="measurements"
        items={observations}
        emptyText="No recent measurements."
        renderItem={(o) => {
          const value = observationValue(o);
          return (
            <RecordItem
              key={o.id}
              title={
                <>
                  <span className="sr-only">{`${o.label}: ${value}${o.unit ? ` ${o.unit}` : ""}`}</span>
                  <span aria-hidden="true" className="block">
                    <span className="block text-xs font-medium uppercase tracking-wide text-stone-500">{o.label}</span>
                    <span className={`${DISPLAY} text-[1.75rem] font-medium leading-tight text-stone-900`}>{value}</span>
                    {o.unit && <span className="ml-1 text-sm text-stone-500">{o.unit}</span>}
                  </span>
                </>
              }
              detail={formatDateTime(o.effective_at)}
              provenance={o.provenance}
            />
          );
        }}
      />
    </Panel>
  );
}
