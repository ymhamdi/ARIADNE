"use client";

import { AppShell } from "@/components/layout/AppShell";
import { PatientRoster, useDoctorWorkspaceApi } from "@/features/doctor-workspace";

export default function DoctorDashboardPage() {
  const api = useDoctorWorkspaceApi();
  return (
    <AppShell title="Doctor Workspace">
      <PatientRoster api={api} />
    </AppShell>
  );
}
