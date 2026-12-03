"use client";

import { AppShell } from "@/components/layout/AppShell";
import { PharmacyWorkspace, usePharmacyApi } from "@/features/pharmacy-workspace";

export default function PharmacyDashboardPage() {
  const api = usePharmacyApi();
  return (
    <AppShell title="Pharmacy Workspace">
      <PharmacyWorkspace api={api} />
    </AppShell>
  );
}
