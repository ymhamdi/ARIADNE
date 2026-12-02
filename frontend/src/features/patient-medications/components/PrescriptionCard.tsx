import React from "react";
import { CircleAlert, CircleCheck, Clock, FilePen, Store, type LucideIcon } from "lucide-react";
import { DISPLAY, formatDateOnly, SURFACE } from "@/features/patient-dashboard";
import {
  dispenseProgress,
  isCurrentPrescription,
  medicationDetail,
  PRESCRIPTION_STATUS_LABELS,
} from "@/features/patient-medications/format";
import type { PrescriptionDTO, PrescriptionStatus } from "@/features/patient-medications/types";

const STATUS_STYLE: Record<PrescriptionStatus, { icon: LucideIcon; className: string }> = {
  draft: { icon: Clock, className: "border-stone-200 bg-stone-50 text-stone-600" },
  signed: { icon: Store, className: "border-brand-100 bg-brand-50 text-brand-700" },
  partially_dispensed: { icon: Clock, className: "border-sky-200 bg-sky-50 text-sky-800" },
  dispensed: { icon: CircleCheck, className: "border-stone-200 bg-white text-stone-700" },
  cancelled: { icon: CircleAlert, className: "border-stone-200 bg-stone-50 text-stone-500" },
  expired: { icon: CircleAlert, className: "border-stone-200 bg-stone-50 text-stone-500" },
};

export function PrescriptionStatusPill({ status }: { status: PrescriptionStatus }) {
  const style = STATUS_STYLE[status];
  const Icon = style.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-medium ${style.className}`}
    >
      <Icon aria-hidden="true" className="h-3.5 w-3.5" strokeWidth={2} />
      {PRESCRIPTION_STATUS_LABELS[status]}
    </span>
  );
}

/** A clinician-signed prescription and how much of each medicine the pharmacy has handed over. */
export function PrescriptionCard({ prescription }: { prescription: PrescriptionDTO }) {
  const titleId = `prescription-${prescription.id}`;
  const current = isCurrentPrescription(prescription);
  const names = prescription.lines.map((l) => l.drug_name).join(", ") || "Prescription";

  return (
    <article aria-labelledby={titleId} className={`${SURFACE} ${current ? "" : "bg-stone-50/70"} p-5`}>
      <header className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between sm:gap-3">
        <div className="min-w-0">
          <p className="flex items-center gap-1.5 text-xs text-stone-500">
            <FilePen aria-hidden="true" className="h-3.5 w-3.5" strokeWidth={1.75} />
            Signed by your clinician · {formatDateOnly(prescription.issued_at)}
          </p>
          <h3 id={titleId} className={`${DISPLAY} mt-1 text-lg font-medium leading-tight text-stone-900`}>
            {names}
          </h3>
        </div>
        <div className="shrink-0">
          <PrescriptionStatusPill status={prescription.status} />
        </div>
      </header>

      <ul aria-label="Medicines on this prescription" className="mt-4 space-y-4">
        {prescription.lines.map((l) => {
          const p = dispenseProgress(l);
          const detail = medicationDetail(l);
          return (
            <li key={l.id} className="space-y-1.5">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                <p className="text-sm font-medium text-stone-900">
                  {l.drug_name}
                  {detail && <span className="font-normal text-stone-600"> · {detail}</span>}
                </p>
                <p className="text-xs tabular-nums text-stone-600">
                  {p.dispensed} of {p.prescribed} dispensed
                </p>
              </div>
              <div aria-hidden="true" className="h-1.5 overflow-hidden rounded-full bg-stone-100">
                <div
                  className={`h-full rounded-full ${p.percent === 100 ? "bg-stone-400" : "bg-brand-600"}`}
                  style={{ width: `${p.percent}%` }}
                />
              </div>
              {(l.duration_text || l.instructions) && (
                <p className="text-xs leading-relaxed text-stone-500">
                  {[l.duration_text, l.instructions].filter(Boolean).join(" · ")}
                </p>
              )}
            </li>
          );
        })}
      </ul>

      {current && (
        <div className="mt-5 grid gap-3 border-t border-stone-100 pt-4 sm:grid-cols-2">
          <dl className="text-sm">
            <dt className="text-xs text-stone-500">Valid until</dt>
            <dd className="font-medium text-stone-900">
              {prescription.valid_until ? formatDateOnly(prescription.valid_until) : "Not stated"}
            </dd>
          </dl>
          {prescription.verification_code ? (
            <dl className="text-sm">
              <dt className="text-xs text-stone-500">Code for the pharmacy</dt>
              <dd className={`${DISPLAY} text-xl font-medium tracking-[0.08em] text-stone-900`}>
                {prescription.verification_code}
              </dd>
            </dl>
          ) : (
            <p className="text-xs leading-relaxed text-stone-500">
              Your pharmacy code is not shown here yet. Ask the clinician who prescribed it.
            </p>
          )}
        </div>
      )}
    </article>
  );
}
