"use client";

import React, { useState } from "react";
import { AIStatusBadge, Alert, Button, Card } from "@/components/ui";
import type { ApiClientContext } from "@/lib/api-client/client";
import { generateHandoverDraft, reviewAIOutput } from "./api";
import { CitationList } from "./CitationList";
import { DraftContent } from "./DraftContent";
import type { AIGenerationDTO, CitationDTO } from "./types";

interface HandoverDraftPanelProps {
  patientId: string;
  apiContext?: ApiClientContext;
  initialDraft?: AIGenerationDTO | null;
  onCitationSelect?: (citation: CitationDTO) => void;
  onReviewed?: (updated: AIGenerationDTO) => void;
}

export function HandoverDraftPanel({
  patientId,
  apiContext = {},
  initialDraft = null,
  onCitationSelect,
  onReviewed,
}: HandoverDraftPanelProps) {
  const [targetSpecialty, setTargetSpecialty] = useState("Medical Oncology");
  const [draft, setDraft] = useState<AIGenerationDTO | null>(initialDraft);
  const [loading, setLoading] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleGenerate() {
    setLoading(true);
    setError(null);
    try {
      const res = await generateHandoverDraft(
        patientId,
        { target_specialty: targetSpecialty },
        apiContext,
      );
      setDraft(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate handover draft.");
    } finally {
      setLoading(false);
    }
  }

  async function handleReview(decision: "approved" | "rejected") {
    if (!draft) return;
    setReviewing(true);
    setError(null);
    try {
      const updated = await reviewAIOutput(draft.generation_id, { decision }, apiContext);
      setDraft(updated);
      onReviewed?.(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit review decision.");
    } finally {
      setReviewing(false);
    }
  }

  const outputObj = draft?.output ?? {};
  const title = typeof outputObj.title === "string" ? outputObj.title : "Clinical Handover Draft";
  const summaryNote =
    typeof outputObj.summary_note === "string" ? outputObj.summary_note : null;
  const missingItems = Array.isArray(outputObj.missing_or_unknown_items)
    ? outputObj.missing_or_unknown_items.map(String)
    : [];
  const canReview =
    draft !== null && (draft.ai_status === "draft" || draft.ai_status === "needs_review");

  return (
    <Card
      title="Clinical Handover Draft"
      subtitle="A summary across conditions, limited to what this account may see. It stays a draft until a clinician or the patient reviews it."
      action={draft ? <AIStatusBadge status={draft.ai_status} /> : undefined}
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-end gap-2">
          <label htmlFor="handover-specialty" className="block w-full text-sm font-medium text-stone-700 sm:w-auto sm:basis-full">
            For which care team
          </label>
          <input
            id="handover-specialty"
            type="text"
            value={targetSpecialty}
            onChange={(e) => setTargetSpecialty(e.target.value)}
            className="w-full min-w-0 rounded-lg border border-stone-300 bg-white px-3 py-1.5 sm:w-auto sm:flex-1 text-sm text-stone-900 focus:border-brand-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/40 sm:max-w-xs"
          />
          <Button onClick={handleGenerate} disabled={loading} size="sm">
            {loading ? "Drafting..." : "Generate Handover Draft"}
          </Button>
        </div>

        {error && (
          <Alert tone="danger" title="Handover Error">
            {error}
          </Alert>
        )}

        {draft && (
          <div className="space-y-3 rounded-lg border border-amber-200 bg-amber-50/40 p-4">
            {canReview ? (
              <Alert tone="warning" title={draft.draft_banner}>
                {summaryNote ??
                  "Verify every allergy, medication, and condition detail against signed records."}
              </Alert>
            ) : (
              <Alert
                tone={draft.ai_status === "approved" ? "success" : "danger"}
                title={draft.ai_status === "approved" ? "Approved after human review" : "Rejected. Do not use."}
              >
                This text was written by AI. It is not a signed clinical record.
              </Alert>
            )}

            <h3 className="text-sm font-semibold text-slate-900">{title}</h3>

            <DraftContent output={outputObj} />

            {missingItems.length > 0 && (
              <div className="rounded-md border border-slate-200 bg-white p-3 text-xs text-slate-700">
                <div className="font-semibold text-slate-900">
                  Follow-up Status Unknown / Pending Human Review:
                </div>
                <ul className="mt-1 list-disc pl-4">
                  {missingItems.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            <CitationList citations={draft.citations} onCitationSelect={onCitationSelect} />

            {canReview && (
              <div className="flex flex-wrap items-center gap-2 pt-2">
                <Button
                  size="sm"
                  disabled={reviewing}
                  onClick={() => handleReview("approved")}
                >
                  Approve Draft
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  disabled={reviewing}
                  onClick={() => handleReview("rejected")}
                >
                  Reject Draft
                </Button>
              </div>
            )}
          </div>
        )}
      </div>
    </Card>
  );
}
