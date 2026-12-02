"use client";

import { PatientScope, usePatientId } from "@/features/patient-dashboard";
import { PatientMedications, useMedicationsApi } from "@/features/patient-medications";

export default function PatientMedicationsPage() {
  const resolution = usePatientId();
  const api = useMedicationsApi();

  return (
    <PatientScope resolution={resolution}>
      {(patientId) => <PatientMedications patientId={patientId} api={api} />}
    </PatientScope>
  );
}
