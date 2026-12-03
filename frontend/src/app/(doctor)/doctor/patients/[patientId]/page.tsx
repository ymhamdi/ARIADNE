"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { AIAssistantSlot } from "@/features/ai-assistant";
import { CancerCasePanel } from "@/features/cancer";
import { DiabetesCasePanel } from "@/features/diabetes";
import {
  DoctorPatientWorkspace,
  USE_MOCKS,
  useClinicianCoordinationApi,
  useDoctorWorkspaceApi,
} from "@/features/doctor-workspace";
import { useAuth } from "@/lib/auth/auth-context";

/**
 * False while Member 6's AI backend answers from its own synthetic stand-ins. Flip to true once
 * `get_ai_orchestrator` passes the real Patient Core, coordination and condition services
 * (care-coordination AGENT_GUIDE, "Member 6 (AI) integration").
 */
const AI_READS_PATIENT_RECORDS = false;

export default function DoctorPatientPage() {
  const { patientId } = useParams<{ patientId: string }>();
  const { workspace, getApiContext } = useAuth();
  const api = useDoctorWorkspaceApi();
  const coordinationApi = useClinicianCoordinationApi();

  // Member 6's assistant has no mock adapter: with mock data the tab explains it is not connected.
  const aiAssistant = USE_MOCKS ? undefined : (
    <AIAssistantSlot
      patientId={patientId}
      viewerRole={workspace.role}
      apiContext={getApiContext()}
    />
  );

  return (
    <AppShell title="Patient">
      <Link href="/doctor/dashboard" className="mb-4 inline-block text-sm text-brand-700 hover:underline">
        ← My patients
      </Link>
      <DoctorPatientWorkspace
        patientId={patientId}
        api={api}
        coordinationApi={coordinationApi}
        conditionRenderers={{
          cancer: CancerCasePanel,
          diabetes: DiabetesCasePanel,
        }}
        aiAssistant={aiAssistant}
        aiUsesSampleData={!AI_READS_PATIENT_RECORDS}
      />
    </AppShell>
  );
}
