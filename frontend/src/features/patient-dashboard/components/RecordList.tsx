import React from "react";
import Link from "next/link";
import { ArrowRight, Sparkles } from "lucide-react";
import { ProvenanceBadge } from "@/components/ui";
import type { ProvenanceMetadata } from "@/lib/types/contracts";
import { groupByReview, SOURCE_TYPE_LABELS } from "@/features/patient-dashboard/format";
import { LINK, PROVENANCE_STYLE } from "@/features/patient-dashboard/components/workspace/tokens";
import type { WithProvenance } from "@/features/patient-dashboard/types";

export interface RecordItemProps {
  title: React.ReactNode;
  detail?: React.ReactNode;
  provenance: ProvenanceMetadata;
}

/** One record line: a provenance marker, the content, and its badge and source always visible. */
export function RecordItem({ title, detail, provenance }: RecordItemProps) {
  const ref = provenance.source_reference;
  const status = provenance.verification_status;
  const unconfirmed = status === "ai_extracted";

  return (
    <li className="flex gap-3 py-3.5 first:pt-0 last:pb-0">
      <span aria-hidden="true" className={`w-[3px] shrink-0 self-stretch rounded-full ${PROVENANCE_STYLE[status].marker}`} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1.5">
          <div className="min-w-0 text-[15px] font-medium leading-snug text-stone-900">{title}</div>
          <ProvenanceBadge status={status} />
        </div>
        {detail && <div className="mt-1 text-sm text-stone-600">{detail}</div>}
        <p className="mt-1.5 text-xs text-stone-500">
          {SOURCE_TYPE_LABELS[provenance.source_type]}
          {ref?.page_number ? ` · page ${ref.page_number}` : ""}
        </p>
        {ref?.text_span && (
          <blockquote className="mt-2 border-l-2 border-stone-300 pl-3 font-[family-name:var(--font-display),ui-serif,Georgia,serif] text-[13px] italic leading-relaxed text-stone-600">
            “{ref.text_span}”
          </blockquote>
        )}
        {unconfirmed && ref?.document_id && (
          <Link href={`/patient/documents/${encodeURIComponent(ref.document_id)}`} className={`mt-2 inline-flex items-center gap-1 text-xs ${LINK}`}>
            Check it against the document
            <ArrowRight aria-hidden="true" className="h-3.5 w-3.5" />
          </Link>
        )}
      </div>
    </li>
  );
}

export interface RecordListProps<T extends WithProvenance> {
  /** Plural noun used in accessible names, e.g. "allergies". */
  label: string;
  items: T[];
  emptyText: string;
  renderItem: (item: T) => React.ReactNode;
}

/**
 * Renders recorded items, then unconfirmed AI extractions in a separate, clearly marked area so
 * they can never be read as part of the confirmed record.
 */
export function RecordList<T extends WithProvenance>({
  label,
  items,
  emptyText,
  renderItem,
}: RecordListProps<T>) {
  const { recorded, awaitingReview } = groupByReview(items);

  return (
    <div className="space-y-4">
      {recorded.length > 0 ? (
        <ul aria-label={`Recorded ${label}`} className="divide-y divide-stone-100">
          {recorded.map(renderItem)}
        </ul>
      ) : (
        <p className="text-sm text-stone-500">
          {awaitingReview.length > 0 ? `No confirmed ${label} yet.` : emptyText}
        </p>
      )}

      {awaitingReview.length > 0 && (
        <section
          aria-label={`${label} awaiting your review`}
          className="rounded-lg border border-dashed border-amber-300 bg-amber-50/50 p-4"
        >
          <div className="mb-3 flex items-start gap-2.5">
            <Sparkles aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" strokeWidth={1.75} />
            <div>
              <h3 className="text-sm font-semibold text-amber-950">Awaiting your review</h3>
              <p className="text-xs leading-relaxed text-amber-900/80">
                Read automatically from an uploaded document. Not part of your confirmed record
                until you review it.
              </p>
            </div>
          </div>
          <ul className="divide-y divide-amber-200/60">{awaitingReview.map(renderItem)}</ul>
        </section>
      )}
    </div>
  );
}
