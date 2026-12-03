"use client";

import { AIAssistantSlot } from "@/features/ai-assistant";
import { PatientScope, usePatientId } from "@/features/patient-dashboard";
import { useAuth } from "@/lib/auth/auth-context";

/** Patient-facing AI Care Assistant (grounded Q&A, Consultation Prep, and Handover Drafts). */
export default function PatientAssistantPage() {
  const resolution = usePatientId();
  const { workspace, getApiContext } = useAuth();

  return (
    <PatientScope resolution={resolution}>
      {(patientId) => (
        <div className="space-y-6">
          <div>
            <h1 className="font-[family-name:var(--font-display)] text-3xl font-medium tracking-tight text-stone-900">
              AI Care Assistant
            </h1>
            <p className="mt-1 text-sm text-stone-600">
              Ask grounded questions about your uploaded records, prepare for an upcoming visit, or draft a care
              handover. Outputs are drafts only and never diagnose or alter prescriptions.
            </p>
          </div>
          <AIAssistantSlot
            patientId={patientId}
            viewerRole={workspace.role}
            apiContext={getApiContext()}
          />
        </div>
      )}
    </PatientScope>
  );
}
