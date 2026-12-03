"use client";

import { useEffect, useState } from "react";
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

function PatientConditionModules({ patientId }: { patientId: string }) {
  const { getApiContext } = useAuth();
  const [cases, setCases] = useState<ConditionCaseDTO[]>([]);

  useEffect(() => {
    if (USE_MOCKS) return;
    let cancelled = false;
    listPatientConditionCases(patientId, getApiContext())
      .then((items) => {
        if (!cancelled) setCases(items.filter((c) => c.status !== "closed"));
      })
      .catch(() => {
        if (!cancelled) setCases([]);
      });
    return () => {
      cancelled = true;
    };
  }, [patientId, getApiContext]);

  if (cases.length === 0) return null;

  return (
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
