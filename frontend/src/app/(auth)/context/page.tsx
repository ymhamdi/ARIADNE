"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { Alert, Button, Card } from "@/components/ui";
import { routeForRole, useAuth } from "@/lib/auth/auth-context";
import type { ActorRole } from "@/lib/types/contracts";

const ROLE_DISPLAY: Record<string, string> = {
  patient: "Patient",
  caregiver: "Caregiver",
  clinician: "Doctor / Clinician",
  clinic_staff: "Clinic Staff",
  pharmacist: "Pharmacist",
  admin: "Organization Admin",
};

export default function WorkspaceContextPage() {
  const router = useRouter();
  const { user, memberships, workspace, selectWorkspace } = useAuth();

  function choose(role: ActorRole, orgId: string | null = null, orgName: string | null = null) {
    selectWorkspace(role, orgId, orgName);
    router.push(routeForRole(role));
  }

  return (
    <AppShell title="Select Active Workspace">
      <div className="mx-auto max-w-xl space-y-4">
        {!user && (
          <Alert tone="warning" title="Not signed in">
            Sign in first to load your authorized personal and organizational workspaces.{" "}
            <Link href="/login" className="font-semibold underline">
              Go to Sign in
            </Link>
          </Alert>
        )}

        <Card
          title="Active Role & Organization Context"
          subtitle="A user can hold multiple roles; every API request enforces your selected context."
        >
          <div className="space-y-3">
            <div className="flex items-center justify-between rounded-xl border border-stone-200 p-3">
              <div>
                <div className="font-medium text-stone-900">Personal Patient Workspace</div>
                <div className="text-xs text-stone-500">Role: patient</div>
              </div>
              <Button
                size="sm"
                variant={workspace.role === "patient" ? "primary" : "secondary"}
                onClick={() => choose("patient")}
              >
                Enter Patient View
              </Button>
            </div>

            <div className="flex items-center justify-between rounded-xl border border-stone-200 p-3">
              <div>
                <div className="font-medium text-stone-900">Delegated Caregiver Workspace</div>
                <div className="text-xs text-stone-500">Role: caregiver (requires active patient grant)</div>
              </div>
              <Button
                size="sm"
                variant={workspace.role === "caregiver" ? "primary" : "secondary"}
                onClick={() => choose("caregiver")}
              >
                Enter Caregiver View
              </Button>
            </div>

            {memberships.map((m) => (
              <div
                key={m.id}
                className="flex items-center justify-between rounded-xl border border-stone-200 bg-stone-50/50 p-3"
              >
                <div>
                  <div className="font-medium text-stone-900">
                    {m.organization_name ?? m.organization_id}
                  </div>
                  <div className="text-xs text-stone-500">
                    Role: {ROLE_DISPLAY[m.role] ?? m.role} ({m.organization_type ?? "org"})
                  </div>
                </div>
                <Button
                  size="sm"
                  variant={
                    workspace.role === m.role && workspace.organizationId === m.organization_id
                      ? "primary"
                      : "secondary"
                  }
                  onClick={() => choose(m.role, m.organization_id, m.organization_name)}
                >
                  Enter {ROLE_DISPLAY[m.role] ?? m.role}
                </Button>
              </div>
            ))}

            {user && memberships.length === 0 && (
              <Alert tone="info" title="No organization memberships on this account">
                Organization roles (Doctor / Clinician, Clinic Staff, Pharmacist) are linked to a clinic or pharmacy.
                To try those portals, sign in on{" "}
                <Link href="/login" className="font-semibold underline">
                  Sign in
                </Link>{" "}
                using one of the seeded demo accounts (<code className="font-mono">dr.amira@waselcare.test</code>,{" "}
                <code className="font-mono">clinic.nadia@waselcare.test</code>, or{" "}
                <code className="font-mono">pharm.karim@waselcare.test</code>).
              </Alert>
            )}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
