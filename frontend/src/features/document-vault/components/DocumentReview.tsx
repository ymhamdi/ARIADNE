"use client";

import React, { useCallback, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CircleCheck, FileSearch, ScanEye } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import {
  DataSourceTag,
  DISPLAY,
  EmptyState,
  LINK,
  LoadingBlock,
  PageHeader,
  Panel,
} from "@/features/patient-dashboard";
import type { DocumentVaultApi } from "@/features/document-vault/api";
import { describeDocumentError } from "@/features/document-vault/errors";
import { DOCUMENT_TYPE_LABELS } from "@/features/document-vault/format";
import { useDocumentReview } from "@/features/document-vault/hooks";
import { FactReviewCard } from "@/features/document-vault/components/FactReviewCard";
import { OriginalFileViewer } from "@/features/document-vault/components/OriginalFileViewer";
import { ProcessingStatusBadge } from "@/features/document-vault/components/ProcessingStatusBadge";
import type { FactReviewRequest, FactValue } from "@/features/document-vault/types";

export interface DocumentReviewProps {
  patientId: string;
  documentId: string;
  api: DocumentVaultApi;
}

const SECTION_HEADING = `${DISPLAY} text-xl font-medium leading-tight text-stone-900`;

export function DocumentReview({ patientId, documentId, api }: DocumentReviewProps) {
  const { state, review, retry } = useDocumentReview(api, patientId, documentId);
  /**
   * Corrections submitted in this session. The provisional review response does not echo the
   * corrected value (D5), so it is kept here, above the cards, which remount when they move from
   * "To review" to "Reviewed".
   */
  const [corrections, setCorrections] = useState<Record<string, Record<string, FactValue>>>({});

  const reviewFact = useCallback(
    async (factId: string, body: FactReviewRequest) => {
      const updated = await review(factId, body);
      if (body.decision === "corrected" && body.corrected_value_json) {
        const value = body.corrected_value_json;
        setCorrections((c) => ({ ...c, [factId]: value }));
      }
      return updated;
    },
    [review],
  );

  return (
    <div className="space-y-8">
      <Link href="/patient/documents" className={`inline-flex items-center gap-1.5 text-sm ${LINK}`}>
        <ArrowLeft aria-hidden="true" className="h-4 w-4" />
        All documents
      </Link>

      {state.status === "loading" && <LoadingBlock label="Loading the document…" rows={3} />}

      {state.status === "error" && <ErrorBlock error={state.error} onRetry={retry} />}

      {state.status === "ready" && (() => {
        const toReview = state.facts.filter((f) => f.review_status === "ai_extracted");
        const reviewed = state.facts.filter((f) => f.review_status !== "ai_extracted");
        const doc = state.document;
        const total = state.facts.length;
        return (
          <>
            <PageHeader
              eyebrow={doc ? (DOCUMENT_TYPE_LABELS[doc.document_type] ?? doc.document_type) : "Document review"}
              title={doc ? doc.title : "Document"}
              aside={
                <div className="flex flex-wrap items-center gap-2">
                  {doc && <ProcessingStatusBadge status={doc.job_status} />}
                  {api.isMock && <DataSourceTag />}
                </div>
              }
            />

            <div className="grid gap-6 lg:grid-cols-12 lg:gap-8">
              <div className="space-y-8 lg:col-span-8">
                <div className="flex gap-3 rounded-xl border border-amber-200/80 bg-[#FCF6E8] px-4 py-4 sm:px-5">
                  <ScanEye aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" strokeWidth={1.75} />
                  <div className="space-y-1 text-sm leading-relaxed text-stone-700">
                    <p className="font-medium text-stone-900">Check before you confirm</p>
                    <p>
                      These details were read from your document automatically. Compare each one with
                      the quoted source text. Only what you confirm is added to your health record;
                      rejected items are not.
                    </p>
                  </div>
                </div>

                {total === 0 ? (
                  <EmptyState icon={<FileSearch />} title="Nothing was extracted from this document.">
                    The file is still stored in your vault.
                  </EmptyState>
                ) : (
                  <>
                    <section aria-labelledby="to-review-heading" className="space-y-4">
                      <h2 id="to-review-heading" className={SECTION_HEADING}>
                        To review ({toReview.length})
                      </h2>
                      {toReview.length === 0 ? (
                        <p className="flex items-center gap-2 text-sm text-stone-600">
                          <CircleCheck aria-hidden="true" className="h-4 w-4 text-brand-700" />
                          Everything from this document has been reviewed.
                        </p>
                      ) : (
                        toReview.map((f) => (
                          <FactReviewCard key={f.id} fact={f} onReview={reviewFact} correction={corrections[f.id]} />
                        ))
                      )}
                    </section>

                    {reviewed.length > 0 && (
                      <section aria-labelledby="reviewed-heading" className="space-y-4">
                        <h2 id="reviewed-heading" className={SECTION_HEADING}>
                          Reviewed ({reviewed.length})
                        </h2>
                        {reviewed.map((f) => (
                          <FactReviewCard key={f.id} fact={f} onReview={reviewFact} correction={corrections[f.id]} />
                        ))}
                      </section>
                    )}
                  </>
                )}
              </div>

              <aside className="space-y-4 lg:col-span-4">
                <div className="space-y-4 lg:sticky lg:top-24">
                  {total > 0 && (
                    <div className="rounded-xl bg-stone-100/80 px-4 py-4">
                      <p className="text-sm text-stone-600">
                        <span className={`${DISPLAY} text-2xl font-medium text-stone-900`}>{reviewed.length}</span>{" "}
                        of {total} reviewed
                      </p>
                      <div
                        aria-hidden="true"
                        className="mt-3 h-1.5 overflow-hidden rounded-full bg-stone-200"
                      >
                        <div
                          className="h-full rounded-full bg-brand-600 transition-[width] duration-300"
                          style={{ width: `${Math.round((reviewed.length / total) * 100)}%` }}
                        />
                      </div>
                    </div>
                  )}
                  <Panel id="original-file" title="Original file">
                    <OriginalFileViewer documentId={documentId} api={api} />
                  </Panel>
                </div>
              </aside>
            </div>
          </>
        );
      })()}
    </div>
  );
}

function ErrorBlock({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const view = describeDocumentError(error);
  return (
    <Alert tone={view.tone} title={view.title}>
      <p>{view.message}</p>
      <Button variant="secondary" size="sm" className="mt-3" onClick={onRetry}>
        Try again
      </Button>
    </Alert>
  );
}
