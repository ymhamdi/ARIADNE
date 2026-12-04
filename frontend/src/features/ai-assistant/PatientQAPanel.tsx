"use client";

import React, { useState } from "react";
import { AIStatusBadge, Alert, Button, Card } from "@/components/ui";
import type { ApiClientContext } from "@/lib/api-client/client";
import { askPatientQuestion } from "./api";
import { CitationList } from "./CitationList";
import type { CitationDTO, CitedQAResponseDTO } from "./types";

interface PatientQAPanelProps {
  patientId: string;
  apiContext?: ApiClientContext;
  onCitationSelect?: (citation: CitationDTO) => void;
  initialResponse?: CitedQAResponseDTO | null;
}

export function PatientQAPanel({
  patientId,
  apiContext = {},
  onCitationSelect,
  initialResponse = null,
}: PatientQAPanelProps) {
  const [question, setQuestion] = useState("");
  const [language, setLanguage] = useState<"en" | "fr">("en");
  const [response, setResponse] = useState<CitedQAResponseDTO | null>(initialResponse);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) return;
    setLoading(true);
    setError(null);
    try {
      const res = await askPatientQuestion(
        patientId,
        { question: trimmed, language },
        apiContext,
      );
      setResponse(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to query AI assistant.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card
      title="Ask about your records"
      subtitle="Answers come only from records this account may see, each with its source. Never a diagnosis or a dose instruction."
      action={response ? <AIStatusBadge status={response.ai_status} /> : undefined}
    >
      <div className="space-y-4">
        <Alert tone="warning" title="AI Draft — Requires Human Review">
          WaselCare AI cannot diagnose conditions or change medication, insulin, or chemotherapy
          doses. Confirm clinical decisions with your care team.
        </Alert>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="flex flex-col gap-2 sm:flex-row">
            <label htmlFor="ai-qa-input" className="sr-only">
              Ask a question about permitted records
            </label>
            <input
              id="ai-qa-input"
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g. What does my discharge sheet say about follow-up?"
              className="min-w-0 flex-1 rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 placeholder:text-stone-500 focus:border-brand-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/40"
            />
            <select
              aria-label="Response language"
              value={language}
              onChange={(e) => setLanguage(e.target.value as "en" | "fr")}
              className="rounded-lg border border-stone-300 bg-white px-2.5 py-2 text-sm text-stone-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/40"
            >
              <option value="en">Answer in English</option>
              <option value="fr">Réponse en français</option>
            </select>
            <Button type="submit" disabled={loading || !question.trim()}>
              {loading ? "Checking records..." : "Ask AI"}
            </Button>
          </div>
        </form>

        {error && (
          <Alert tone="danger" title="Request Blocked or Unavailable">
            {error}
          </Alert>
        )}

        {response && (
          <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-medium text-slate-500">
                {response.draft_banner}
              </span>
              <span className="text-xs text-slate-400">
                {response.model_name} ({response.prompt_version})
              </span>
            </div>

            {response.insufficient_evidence && (
              <Alert tone="info" title="Insufficient Evidence in Permitted Records">
                {response.uncertainty_note ??
                  "Not enough information in your currently permitted records."}
              </Alert>
            )}

            <p className="whitespace-pre-line text-sm text-slate-800">{response.answer}</p>

            <CitationList citations={response.citations} onCitationSelect={onCitationSelect} />
          </div>
        )}
      </div>
    </Card>
  );
}
