import React from "react";
import { ChevronDown, Info } from "lucide-react";
import { AIStatusBadge, ProvenanceBadge } from "@/components/ui";
import type { VerificationStatus } from "@/lib/types/contracts";
import { FOCUS, PROVENANCE_STYLE } from "@/features/patient-dashboard";

const DESCRIPTIONS: { status: VerificationStatus; text: string }[] = [
  { status: "clinician_verified", text: "Recorded or confirmed by a clinician." },
  { status: "patient_confirmed", text: "Read from one of your documents, then checked and confirmed by you." },
  { status: "self_reported", text: "Entered or uploaded by you. Not checked by a clinician." },
  {
    status: "ai_extracted",
    text: "Read from a document by AI and not confirmed yet. Do not rely on it until it is reviewed.",
  },
  { status: "rejected", text: "Reviewed and rejected. Kept only as a record that it happened." },
];

/** Explains the shared provenance badges in plain language. Uses Member 1's badges unchanged. */
export function ProvenanceLegend() {
  return (
    <details className="group rounded-xl border border-stone-200/80 bg-white/70 text-sm">
      <summary
        className={`flex cursor-pointer list-none items-center gap-2 rounded-xl px-4 py-2.5 font-medium text-stone-700 hover:text-stone-900 [&::-webkit-details-marker]:hidden ${FOCUS}`}
      >
        <Info aria-hidden="true" className="h-4 w-4 text-stone-400" strokeWidth={1.75} />
        What do the labels mean?
        <ChevronDown aria-hidden="true" className="ml-auto h-4 w-4 text-stone-400 transition-transform duration-150 group-open:rotate-180" />
      </summary>
      <dl className="grid gap-x-6 gap-y-3 border-t border-stone-100 px-4 py-4 sm:grid-cols-2">
        {DESCRIPTIONS.map(({ status, text }) => (
          <div key={status} className="flex gap-3">
            <span aria-hidden="true" className={`mt-1 w-[3px] shrink-0 self-stretch rounded-full ${PROVENANCE_STYLE[status].marker}`} />
            <div className="space-y-1">
              <dt>
                <ProvenanceBadge status={status} />
              </dt>
              <dd className="text-[13px] leading-relaxed text-stone-600">{text}</dd>
            </div>
          </div>
        ))}
        <div className="flex gap-3">
          <span aria-hidden="true" className="mt-1 w-0 shrink-0 self-stretch border-l-[3px] border-dashed border-amber-400" />
          <div className="space-y-1">
            <dt>
              <AIStatusBadge status="draft" />
            </dt>
            <dd className="text-[13px] leading-relaxed text-stone-600">
              Written by AI and waiting for a person to review it. AI output only appears in your
              timeline after it has been reviewed.
            </dd>
          </div>
        </div>
      </dl>
    </details>
  );
}
