"use client";

import { PatientScope, usePatientId } from "@/features/patient-dashboard";
import { DocumentVault, useDocumentVaultApi } from "@/features/document-vault";

export default function PatientDocumentsPage() {
  const resolution = usePatientId();
  const api = useDocumentVaultApi();

  return (
    <PatientScope resolution={resolution}>
      {(patientId) => <DocumentVault patientId={patientId} api={api} />}
    </PatientScope>
  );
}
