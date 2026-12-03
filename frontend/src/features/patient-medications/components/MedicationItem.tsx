import React from "react";
import { ProvenanceBadge } from "@/components/ui";
import { DISPLAY, PROVENANCE_STYLE, SOURCE_TYPE_LABELS, Tag } from "@/features/patient-dashboard";
import { medicationDetail } from "@/features/patient-medications/format";
import type { MedicationStatementDTO } from "@/features/patient-medications/types";

const STATUS_TEXT = { active: null, stopped: "Stopped", completed: "Course finished" } as const;

/** One medicine with where it came from and how far it has been checked. */
export function MedicationItem({ medication }: { medication: MedicationStatementDTO }) {
  const status = medication.provenance.verification_status;
  const detail = medicationDetail(medication);
  const titleId = `medication-${medication.id}`;
  const linked = (medication.condition_case_ids?.length ?? 0) > 0;
  const past = medication.status !== "active";

  return (
    <article
      aria-labelledby={titleId}
      className={`flex gap-4 rounded-xl border px-4 py-4 shadow-[0_1px_2px_rgba(41,37,36,0.04)] sm:px-5 ${PROVENANCE_STYLE[status].surface}`}
    >
      <span aria-hidden="true" className={`w-[3px] shrink-0 self-stretch rounded-full ${PROVENANCE_STYLE[status].marker}`} />
      <div className="min-w-0 flex-1 space-y-1.5">
        <div className="flex flex-col gap-1.5 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
          <div className="min-w-0">
            <h3
              id={titleId}
              className={`${DISPLAY} text-lg font-medium leading-tight ${past ? "text-stone-500" : "text-stone-900"}`}
            >
              {medication.drug_name}
            </h3>
            {detail && <p className="mt-0.5 text-sm text-stone-600">{detail}</p>}
          </div>
          <div className="shrink-0">
            <ProvenanceBadge status={status} />
          </div>
        </div>
        <p className="text-xs text-stone-500">
          {SOURCE_TYPE_LABELS[medication.provenance.source_type] ?? medication.provenance.source_type}
          {STATUS_TEXT[medication.status] && ` · ${STATUS_TEXT[medication.status]}`}
        </p>
        {(medication.prescription_line_id || linked) && (
          <div className="flex flex-wrap gap-2 pt-0.5">
            {medication.prescription_line_id && <Tag tone="teal">From a prescription</Tag>}
            {linked && <Tag>Linked to a condition follow-up</Tag>}
          </div>
        )}
      </div>
    </article>
  );
}
