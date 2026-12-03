"use client";

import { useParams } from "next/navigation";
import { PatientScope, usePatientId } from "@/features/patient-dashboard";
import { DocumentReview, useDocumentVaultApi } from "@/features/document-vault";

export default function PatientDocumentReviewPage() {
  const { documentId } = useParams<{ documentId: string }>();
  const resolution = usePatientId();
  const api = useDocumentVaultApi();

  return (
    <PatientScope resolution={resolution}>
      {(patientId) => <DocumentReview patientId={patientId} documentId={documentId} api={api} />}
    </PatientScope>
  );
}
