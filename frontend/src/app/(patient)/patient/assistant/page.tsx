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
            <h1 className="font-[family-name:var(--font-display)] text-[2rem] font-medium leading-[1.1] tracking-[-0.01em] text-stone-900 sm:text-[2.5rem]">
              AI Care Assistant
            </h1>
            <p className="mt-2 max-w-2xl text-[15px] leading-relaxed text-stone-600">
              Ask about your own records, get ready for a visit, or draft a summary for another care team.
              Everything here is a draft: it never diagnoses and never changes a prescription.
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
