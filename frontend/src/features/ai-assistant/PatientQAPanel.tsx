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
      title="Cited Record Q&A Assistant"
      subtitle="Answers are grounded strictly in your permitted documents. Never a diagnosis or dosing order."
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
              placeholder="Ask about your discharge summary, medications, or upcoming checks..."
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none"
            />
            <select
              aria-label="Response language"
              value={language}
              onChange={(e) => setLanguage(e.target.value as "en" | "fr")}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-700"
            >
              <option value="en">EN</option>
              <option value="fr">FR</option>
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
