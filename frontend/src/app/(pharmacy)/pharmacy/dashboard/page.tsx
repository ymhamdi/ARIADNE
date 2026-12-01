import { AppShell } from "@/components/layout/AppShell";
import { Alert, Card } from "@/components/ui";

export default function PharmacyDashboardPlaceholder() {
  return (
    <AppShell title="Pharmacy Workspace">
      <Card title="Prescription Verification & Dispensing" subtitle="Owned by Member 4 (Phase 3)">
        <Alert tone="info">
          Phase 2 route shell ready. Member 4 implements least-privilege Rx verification and
          dispense recording here.
        </Alert>
      </Card>
    </AppShell>
  );
}
