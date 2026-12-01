import { AppShell } from "@/components/layout/AppShell";
import { Alert, Card } from "@/components/ui";

export default function DoctorDashboardPlaceholder() {
  return (
    <AppShell title="Doctor Workspace">
      <Card title="Clinician Roster & Patient Brief" subtitle="Owned by Member 4 (Phase 3)">
        <Alert tone="info">
          Phase 2 route shell ready. Member 4 implements assigned patient roster, consultation
          notes, prescription authoring, and Condition/AI slots here.
        </Alert>
      </Card>
    </AppShell>
  );
}
