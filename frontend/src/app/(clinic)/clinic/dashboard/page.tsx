import { AppShell } from "@/components/layout/AppShell";
import { Alert, Card } from "@/components/ui";

export default function ClinicDashboardPlaceholder() {
  return (
    <AppShell title="Clinic Workspace">
      <Card title="Clinic Onboarding & Scheduling" subtitle="Owned by Member 4 (Phase 3)">
        <Alert tone="info">
          Phase 2 route shell ready. Member 4 implements provisional patient onboarding, care-team
          assignments, and appointments here.
        </Alert>
      </Card>
    </AppShell>
  );
}
