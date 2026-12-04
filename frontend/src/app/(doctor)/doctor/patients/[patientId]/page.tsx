"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { AIAssistantSlot } from "@/features/ai-assistant";
import { CancerCasePanel } from "@/features/cancer";
import { activateConditionCase } from "@/features/conditions";
import { DiabetesCasePanel } from "@/features/diabetes";
import {
  DoctorPatientWorkspace,
  USE_MOCKS,
  useClinicianCoordinationApi,
  useDoctorWorkspaceApi,
} from "@/features/doctor-workspace";
import { useAuth } from "@/lib/auth/auth-context";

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
        onActivateCondition={
          USE_MOCKS
            ? undefined
            : async (moduleType) => {
                await activateConditionCase(patientId, { module_type: moduleType }, getApiContext());
              }
        }
      />
    </AppShell>
  );
}
