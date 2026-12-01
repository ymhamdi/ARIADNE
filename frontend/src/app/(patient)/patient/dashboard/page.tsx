import { AppShell } from "@/components/layout/AppShell";
import { Alert, Card } from "@/components/ui";

export default function PatientDashboardPlaceholder() {
  return (
    <AppShell title="Patient Workspace">
      <Card title="Patient Dashboard" subtitle="Owned by Member 3 (Phase 3)">
        <Alert tone="info">
          Phase 2 route shell ready. Member 3 implements patient summary, timeline, document vault,
          medications, and caregiver sharing here.
        </Alert>
      </Card>
    </AppShell>
  );
}
