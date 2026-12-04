"use client";

import React, { useState } from "react";
import { Alert, Button, ProvenanceBadge } from "@/components/ui";
import { DISPLAY, PROVENANCE_STYLE } from "@/features/patient-dashboard";
import { describeDocumentError } from "@/features/document-vault/errors";
import { factCategoryLabel, formatFactValue, humanize } from "@/features/document-vault/format";
import { FactCorrectionForm } from "@/features/document-vault/components/FactCorrectionForm";
import type { ExtractedFactDTO, FactReviewRequest, FactValue } from "@/features/document-vault/types";
import { canonicalHash } from "@/features/trust-ledger/canonical";
import { recordTrustedAction } from "@/features/trust-ledger/actions";
import { RecordTrustSeal } from "@/features/trust-ledger/components/TrustSeal";

/** Receipt AFTER the server recorded the review. Never blocks it; a failure shows "Not signed". */
async function signFactReview(fact: ExtractedFactDTO, body: FactReviewRequest): Promise<void> {
  if (body.decision !== "confirmed" && body.decision !== "corrected") return;
  try {
    await recordTrustedAction({
      kind: body.decision === "confirmed" ? "fact.confirmed" : "fact.corrected",
      actor: "patient",
      subjectId: fact.id,
      payload: {
        fact_id: fact.id,
        document_id: fact.document_id,
        fact_category: String(fact.fact_category),
        decision: body.decision,
        extracted_value_sha256: await canonicalHash(fact.extracted_value_json),
        corrected_value_sha256: body.corrected_value_json ? await canonicalHash(body.corrected_value_json) : null,
      },
    });
  } catch {
    // recordTrustedAction already turns failures into a "Not signed" seal.
  }
}

export interface FactReviewCardProps {
  fact: ExtractedFactDTO;
  /** Resolves with the server's updated fact; rejects with an API error. */
  onReview: (factId: string, body: FactReviewRequest) => Promise<unknown>;
  /** The patient's submitted correction, shown alongside (never instead of) the original. */
  correction?: Record<string, FactValue> | null;
}

type Mode = "idle" | "editing" | "confirm_reject";

function Values({ values, label }: { values: Record<string, FactValue>; label: string }) {
  return (
    <dl aria-label={label} className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
      {Object.entries(values).map(([key, value]) => (
        <div key={key} className="contents">
          <dt className="text-stone-500">{humanize(key)}</dt>
          <dd className="font-medium text-stone-900">{formatFactValue(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

/** One extracted fact shown side by side with the exact source text it was read from. */
export function FactReviewCard({ fact, onReview, correction = null }: FactReviewCardProps) {
  const [mode, setMode] = useState<Mode>("idle");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const titleId = `fact-${fact.id}`;
  const pending = fact.review_status === "ai_extracted";
  const ref = fact.source_reference;

  async function submit(body: FactReviewRequest) {
    setBusy(true);
    setError(null);
    try {
      await onReview(fact.id, body);
      setMode("idle");
      void signFactReview(fact, body);
    } catch (err) {
      const view = describeDocumentError(err);
      setError(`${view.title}: ${view.message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article
      aria-labelledby={titleId}
      className={`rounded-xl border p-5 shadow-[0_1px_2px_rgba(41,37,36,0.04)] sm:p-6 ${PROVENANCE_STYLE[fact.review_status].surface}`}
    >
      <header className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <h3 id={titleId} className={`${DISPLAY} text-lg font-medium leading-tight text-stone-900`}>
          {factCategoryLabel(fact.fact_category)}
        </h3>
        <div className="flex flex-wrap items-center gap-2">
          <ProvenanceBadge status={fact.review_status} />
          <RecordTrustSeal subjectId={fact.id} />
        </div>
      </header>

      <div className="grid gap-5 md:grid-cols-2">
        <section aria-label="What was read" className="space-y-2">
          <h4 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-stone-500">What was read</h4>
          <Values values={fact.extracted_value_json} label="Extracted values" />
          <p className="pt-1 text-xs text-stone-500">AI confidence: {Math.round(fact.confidence * 100)}%</p>
          {correction && (
            <div className="space-y-1.5 rounded-lg border border-sky-100 bg-sky-50/70 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-sky-900">Your correction</h4>
              <Values values={correction} label="Your correction" />
            </div>
          )}
        </section>

        <section aria-label="Source in the document" className="space-y-2 md:border-l md:border-stone-200/70 md:pl-5">
          <h4 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-stone-500">Source in the document</h4>
          {ref?.text_span ? (
            <>
              <p className="text-xs text-stone-500">
                {ref.page_number ? `Page ${ref.page_number}` : "Page unknown"}
                {ref.section ? ` · ${ref.section}` : ""}
              </p>
              <blockquote className={`${DISPLAY} rounded-r-lg border-l-[3px] border-amber-300 bg-white/80 px-4 py-3 text-[17px] italic leading-snug text-stone-800`}>
                “{ref.text_span}”
              </blockquote>
            </>
          ) : (
            <Alert tone="warning">
              No source text was recorded for this item. Do not confirm it without checking the
              original document.
            </Alert>
          )}
        </section>
      </div>

      {error && (
        <Alert tone="warning" className="mt-3">
          {error}
        </Alert>
      )}

      {pending && mode === "idle" && (
        <div className="mt-5 flex flex-wrap gap-2 border-t border-stone-200/70 pt-4">
          <Button size="sm" disabled={busy} onClick={() => void submit({ decision: "confirmed" })}>
            Confirm
          </Button>
          <Button size="sm" variant="secondary" disabled={busy} onClick={() => setMode("editing")}>
            Edit & confirm
          </Button>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => setMode("confirm_reject")}>
            Reject
          </Button>
        </div>
      )}

      {pending && mode === "editing" && (
        <div className="mt-5 border-t border-stone-200/70 pt-4">
          <FactCorrectionForm
            original={fact.extracted_value_json}
            busy={busy}
            onCancel={() => setMode("idle")}
            onSubmit={(corrected, comment) =>
              void submit({ decision: "corrected", corrected_value_json: corrected, ...(comment ? { comment } : {}) })
            }
          />
        </div>
      )}

      {pending && mode === "confirm_reject" && (
        <div role="group" aria-label="Confirm rejection" className="mt-5 rounded-lg border border-rose-200 bg-rose-50 p-4">
          <p className="text-sm text-rose-900">Reject this item? It will not be added to your health record.</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button size="sm" variant="danger" disabled={busy} onClick={() => void submit({ decision: "rejected" })}>
              Yes, reject
            </Button>
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => setMode("idle")}>
              Cancel
            </Button>
          </div>
        </div>
      )}
    </article>
  );
}
