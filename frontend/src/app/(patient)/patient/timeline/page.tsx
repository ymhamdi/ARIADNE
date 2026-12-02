"use client";

import { PatientScope, usePatientId } from "@/features/patient-dashboard";
import { PatientTimeline, useTimelineApi } from "@/features/timeline";

export default function PatientTimelinePage() {
  const resolution = usePatientId();
  const api = useTimelineApi();

  return (
    <PatientScope resolution={resolution}>
      {(patientId) => <PatientTimeline patientId={patientId} api={api} />}
    </PatientScope>
  );
}
