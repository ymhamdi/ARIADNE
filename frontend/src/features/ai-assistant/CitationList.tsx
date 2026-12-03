"use client";

import React from "react";
import { Badge } from "@/components/ui";
import type { CitationDTO } from "./types";

interface CitationListProps {
  citations: CitationDTO[];
  onCitationSelect?: (citation: CitationDTO) => void;
}

export function CitationList({ citations, onCitationSelect }: CitationListProps) {
  if (citations.length === 0) {
    return (
      <p className="text-xs text-slate-500">
        No source citations attached to this response.
      </p>
    );
  }

  return (
    <div className="space-y-2" aria-label="Source citations">
      <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
        Grounded Citations ({citations.length})
      </div>
      <ul className="space-y-1.5">
        {citations.map((cit, idx) => {
          const shortDoc = cit.document_id.slice(0, 8);
          const pageLabel = cit.page_number ? `p.${cit.page_number}` : "record";
          return (
            <li key={`${cit.document_id}-${cit.page_number ?? "x"}-${idx}`}>
              <button
                type="button"
                onClick={() => onCitationSelect?.(cit)}
                className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-left text-xs transition-colors hover:border-sky-300 hover:bg-sky-50"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-slate-800">
                    Doc {shortDoc} ({pageLabel})
                  </span>
                  {cit.section && <span className="text-slate-600">• {cit.section}</span>}
                  <Badge tone="info">{cit.data_category}</Badge>
                </div>
                {cit.text_span && (
                  <p className="mt-1 line-clamp-2 text-slate-600">“{cit.text_span}”</p>
                )}
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
