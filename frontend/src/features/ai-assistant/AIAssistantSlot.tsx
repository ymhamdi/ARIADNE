"use client";

import React from "react";
import { Alert } from "@/components/ui";
import type { ApiClientContext } from "@/lib/api-client/client";
import type { ActorRole } from "@/lib/types/contracts";
import { ConsultationPrepCard } from "./ConsultationPrepCard";
import { HandoverDraftPanel } from "./HandoverDraftPanel";
import { PatientQAPanel } from "./PatientQAPanel";
import type { CitationDTO } from "./types";

interface AIAssistantSlotProps {
  patientId: string;
  viewerRole: ActorRole;
  apiContext?: ApiClientContext;
  onCitationSelect?: (citation: CitationDTO) => void;
}

export function AIAssistantSlot({
  patientId,
  viewerRole,
  apiContext = {},
  onCitationSelect,
}: AIAssistantSlotProps) {
  if (viewerRole === "pharmacist" || viewerRole === "clinic_staff") {
    return (
      <Alert tone="info" title="AI Record Assistant Restricted">
        Your active role ({viewerRole}) is scoped to operational workflows only and cannot access
        clinical AI summaries.
      </Alert>
    );
  }

  return (
    <div className="space-y-4">
      <PatientQAPanel
        patientId={patientId}
        apiContext={apiContext}
        onCitationSelect={onCitationSelect}
      />
      <ConsultationPrepCard
        patientId={patientId}
        apiContext={apiContext}
        onCitationSelect={onCitationSelect}
      />
      {(viewerRole === "clinician" || viewerRole === "patient") && (
        <HandoverDraftPanel
          patientId={patientId}
          apiContext={apiContext}
          onCitationSelect={onCitationSelect}
        />
      )}
    </div>
  );
}
