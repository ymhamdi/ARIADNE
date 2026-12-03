"use client";

import { PatientScope, usePatientId } from "@/features/patient-dashboard";
import { SharingCenter, useSharingApi } from "@/features/caregiver-access";

export default function PatientSharingPage() {
  const resolution = usePatientId();
  const api = useSharingApi();

  return (
    <PatientScope resolution={resolution}>
      {(patientId) => <SharingCenter patientId={patientId} api={api} />}
    </PatientScope>
  );
}
