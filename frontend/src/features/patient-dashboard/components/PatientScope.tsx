import React from "react";
import { Alert } from "@/components/ui";
import type { PatientIdResolution } from "@/features/patient-dashboard/hooks";

export interface PatientScopeProps {
  resolution: PatientIdResolution;
  /** Rendered only once a patient ID is known, so nothing is fetched without one. */
  children: (patientId: string) => React.ReactNode;
}

export function PatientScope({ resolution, children }: PatientScopeProps) {
  if (resolution.status === "resolved") return <>{children(resolution.patientId)}</>;

  return (
    <Alert tone="warning" title="Patient record not linked yet">
      You are signed in, but ARIADNE cannot yet look up which patient record belongs to your
      account. This integration is still pending, so no health data was requested. Developers can
      run the app with <code>NEXT_PUBLIC_USE_MOCKS=true</code> to use synthetic data.
    </Alert>
  );
}
