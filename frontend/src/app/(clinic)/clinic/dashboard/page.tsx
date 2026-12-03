"use client";

import { AppShell } from "@/components/layout/AppShell";
import {
  ClinicWorkspace,
  SYNTHETIC_CLINIC,
  USE_MOCKS,
  useClinicApi,
  useClinicCoordinationApi,
} from "@/features/clinic-workspace";
import { useAuth } from "@/lib/auth/auth-context";

export default function ClinicDashboardPage() {
  const { workspace } = useAuth();
  const api = useClinicApi();
  const coordinationApi = useClinicCoordinationApi();
  const organizationId = USE_MOCKS ? SYNTHETIC_CLINIC.organizationId : workspace.organizationId;

  return (
    <AppShell title="Clinic Workspace">
      <ClinicWorkspace api={api} coordinationApi={coordinationApi} organizationId={organizationId} />
    </AppShell>
  );
}
