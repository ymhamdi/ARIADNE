"use client";

import React, { useState } from "react";
import { AIStatusBadge, Alert, Badge, Button, Card } from "@/components/ui";
import type { ApiClientContext } from "@/lib/api-client/client";
import { fetchCoordinationFlags, generateConsultationPrep } from "./api";
import { CitationList } from "./CitationList";
import type { AIGenerationDTO, CitationDTO, CoordinationFlagsResponseDTO } from "./types";

interface ConsultationPrepCardProps {
  patientId: string;
  apiContext?: ApiClientContext;
  initialPrep?: AIGenerationDTO | null;
  initialFlags?: CoordinationFlagsResponseDTO | null;
  onCitationSelect?: (citation: CitationDTO) => void;
}

export function ConsultationPrepCard({
  patientId,
  apiContext = {},
  initialPrep = null,
  initialFlags = null,
  onCitationSelect,
}: ConsultationPrepCardProps) {
  const [prep, setPrep] = useState<AIGenerationDTO | null>(initialPrep);
  const [flagsReport, setFlagsReport] = useState<CoordinationFlagsResponseDTO | null>(initialFlags);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handlePrepare() {
    setLoading(true);
    setError(null);
    try {
      const [prepRes, flagsRes] = await Promise.all([
        generateConsultationPrep(patientId, {}, apiContext),
        fetchCoordinationFlags(patientId, apiContext),
      ]);
      setPrep(prepRes);
      setFlagsReport(flagsRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to prepare consultation summary.");
    } finally {
      setLoading(false);
    }
  }

  const output = prep?.output ?? {};
  const suggestedQuestions = Array.isArray(output.suggested_questions)
    ? output.suggested_questions.map(String)
    : [];
  const medsSummary = Array.isArray(output.medications_summary)
    ? output.medications_summary.map(String)
    : [];

  return (
    <Card
      title="Consultation Preparation & Follow-Up Flags"
      subtitle="Pre-visit brief and non-diagnostic coordination reminders."
      action={prep ? <AIStatusBadge status={prep.ai_status} /> : undefined}
    >
      <div className="space-y-4">
        <Button onClick={handlePrepare} disabled={loading} size="sm">
          {loading ? "Preparing..." : "Prepare Pre-Visit Summary"}
        </Button>

        {error && (
          <Alert tone="danger" title="Consultation Prep Unavailable">
            {error}
          </Alert>
        )}

        {prep && (
          <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-medium text-amber-800">{prep.draft_banner}</div>

            {medsSummary.length > 0 && (
              <div>
                <div className="text-xs font-semibold text-slate-700">Active Medications</div>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  {medsSummary.map((m, idx) => (
                    <Badge key={idx} tone="neutral">
                      {m}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            {suggestedQuestions.length > 0 && (
              <div>
                <div className="text-xs font-semibold text-slate-700">
                  Suggested Questions for Your Visit
                </div>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-sm text-slate-700">
                  {suggestedQuestions.map((q, idx) => (
                    <li key={idx}>{q}</li>
                  ))}
                </ul>
              </div>
            )}

            <CitationList citations={prep.citations} onCitationSelect={onCitationSelect} />
          </div>
        )}

        {flagsReport && flagsReport.flags.length > 0 && (
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Coordination & Follow-Up Alerts (Non-Diagnostic)
            </div>
            {flagsReport.flags.map((flag) => (
              <Alert key={flag.flag_id} tone="info" title={flag.title}>
                <p>{flag.description}</p>
                <p className="mt-1 text-xs font-medium text-slate-600">{flag.status_label}</p>
              </Alert>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
}
