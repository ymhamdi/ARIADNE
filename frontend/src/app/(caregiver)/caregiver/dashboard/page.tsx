import { AppShell } from "@/components/layout/AppShell";
import { Alert, Card } from "@/components/ui";

export default function CaregiverDashboardPlaceholder() {
  return (
    <AppShell title="Caregiver Workspace">
      <Card title="Caregiver Limited View" subtitle="Owned by Member 3 (Phase 3)">
        <Alert tone="info">
          Phase 2 route shell ready. Displays only explicitly delegated patient tasks and
          appointments.
        </Alert>
      </Card>
    </AppShell>
  );
}
