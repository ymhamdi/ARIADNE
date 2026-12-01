"use client";

import { useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { Alert, Button, Card } from "@/components/ui";
import { routeForRole, useAuth } from "@/lib/auth/auth-context";
import type { ActorRole } from "@/lib/types/contracts";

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
            Sign in first to load your authorized personal and organizational workspaces.
          </Alert>
        )}

        <Card
          title="Active Role & Organization Context"
          subtitle="A user can hold multiple roles; every API request enforces your selected context."
        >
          <div className="space-y-3">
            <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
              <div>
                <div className="font-medium text-slate-900">Personal Patient Workspace</div>
                <div className="text-xs text-slate-500">Role: patient</div>
              </div>
              <Button
                size="sm"
                variant={workspace.role === "patient" ? "primary" : "secondary"}
                onClick={() => choose("patient")}
              >
                Enter Patient View
              </Button>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
              <div>
                <div className="font-medium text-slate-900">Delegated Caregiver Workspace</div>
                <div className="text-xs text-slate-500">Role: caregiver (requires active patient grant)</div>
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
                className="flex items-center justify-between rounded-lg border border-slate-200 p-3"
              >
                <div>
                  <div className="font-medium text-slate-900">
                    {m.organization_name ?? m.organization_id}
                  </div>
                  <div className="text-xs text-slate-500">
                    Role: {m.role} ({m.organization_type ?? "org"})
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
                  Enter {m.role}
                </Button>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
