"use client";

import { useEffect, useState } from "react";
import { Alert } from "@/components/ui";
import { CancerCasePanel } from "@/features/cancer";
import {
  type ConditionCaseDTO,
  ConditionModulesSlot,
  listPatientConditionCases,
} from "@/features/conditions";
import { DiabetesCasePanel } from "@/features/diabetes";
import {
  PatientDashboard,
  PatientScope,
  UpcomingCare,
  USE_MOCKS,
  useCareApi,
  usePatientCoreApi,
  usePatientId,
} from "@/features/patient-dashboard";
import { RecentActivity, useTimelineApi } from "@/features/timeline";
import { useAuth } from "@/lib/auth/auth-context";

const DIABETES_KW = /\b(diabet\w*|hba1c|e10|e11)\b/i;
const CANCER_KW = /\b(cancer|carcinoma|oncolog\w*|lymphoma|leukemia|melanoma|sarcoma)\b/i;

function PatientConditionModules({ patientId }: { patientId: string }) {
  const { getApiContext } = useAuth();
  const coreApi = usePatientCoreApi();
  const [cases, setCases] = useState<ConditionCaseDTO[]>([]);
  const [suggested, setSuggested] = useState<string[]>([]);

  useEffect(() => {
    if (USE_MOCKS) return;
    let cancelled = false;
    Promise.all([
      listPatientConditionCases(patientId, getApiContext()).catch(() => []),
      coreApi.getSummary(patientId).catch(() => null),
    ]).then(([items, summary]) => {
      if (cancelled) return;
      const openCases = items.filter((c) => c.status !== "closed");
      setCases(openCases);
      if (!summary) return;
      const openTypes = new Set(openCases.map((c) => c.module_type));
      const condText = summary.conditions.map((c) => c.label).join(" ");
      const hints: string[] = [];
      if (DIABETES_KW.test(condText) && !openTypes.has("diabetes")) hints.push("Diabetes");
      if (CANCER_KW.test(condText) && !openTypes.has("cancer")) hints.push("Oncology");
      setSuggested(hints);
    });
    return () => {
      cancelled = true;
    };
  }, [patientId, getApiContext, coreApi]);

  return (
    <>
      {suggested.length > 0 && (
        <Alert tone="info" title={`Available care modules: ${suggested.join(" & ")}`}>
          Your confirmed medical history references a condition supported by WaselCare&apos;s{" "}
          <strong>{suggested.join(" & ")}</strong> tracking module. Ask your treating clinician to activate it on
          your care brief so glucose logs, treatment plans, and condition-aware AI prep appear here.
        </Alert>
      )}
      {cases.length > 0 && (
        <ConditionModulesSlot
          patientId={patientId}
          cases={cases}
          viewerMode="patient"
          canEdit
          renderers={{
            cancer: CancerCasePanel,
            diabetes: DiabetesCasePanel,
          }}
        />
      )}
    </>
  );
}

/** Header and navigation come from `app/(patient)/layout.tsx` (PatientShell). */
export default function PatientDashboardPage() {
  const resolution = usePatientId();
  const api = usePatientCoreApi();
  const timelineApi = useTimelineApi();
  const careApi = useCareApi();

  return (
    <PatientScope resolution={resolution}>
      {(patientId) => (
        <div className="space-y-8">
          <PatientDashboard
            patientId={patientId}
            api={api}
            recentActivity={<RecentActivity patientId={patientId} api={timelineApi} />}
            upcoming={<UpcomingCare patientId={patientId} api={careApi} />}
          />
          <PatientConditionModules patientId={patientId} />
        </div>
      )}
    </PatientScope>
  );
}
