"use client";

import { PatientCareTasks, PatientScope, useCareApi, usePatientId } from "@/features/patient-dashboard";

export default function PatientCareTasksPage() {
  const resolution = usePatientId();
  const api = useCareApi();

  return (
    <PatientScope resolution={resolution}>
      {(patientId) => <PatientCareTasks patientId={patientId} api={api} />}
    </PatientScope>
  );
}
