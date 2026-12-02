"use client";

import {
  PatientDashboard,
  PatientScope,
  usePatientCoreApi,
  usePatientId,
} from "@/features/patient-dashboard";
import { RecentActivity, useTimelineApi } from "@/features/timeline";

/** Header and navigation come from `app/(patient)/layout.tsx` (PatientShell). */
export default function PatientDashboardPage() {
  const resolution = usePatientId();
  const api = usePatientCoreApi();
  const timelineApi = useTimelineApi();

  return (
    <PatientScope resolution={resolution}>
      {(patientId) => (
        <PatientDashboard
          patientId={patientId}
          api={api}
          recentActivity={<RecentActivity patientId={patientId} api={timelineApi} />}
        />
      )}
    </PatientScope>
  );
}
