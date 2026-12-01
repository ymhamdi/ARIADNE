"use client";

import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { Button, Card } from "@/components/ui";
import { routeForRole, useAuth } from "@/lib/auth/auth-context";

export default function HomePage() {
  const { user, workspace } = useAuth();

  return (
    <AppShell title="Platform Portal">
      <div className="grid gap-6 md:grid-cols-2">
        <Card
          title="WaselCare Platform"
          subtitle="Role-based healthcare coordination built on one longitudinal Patient Core."
        >
          <p className="mb-4 text-sm text-slate-600">
            Phase 2 technical foundation is active. Sign in or register a synthetic account to enter
            your authorized workspace.
          </p>
          <div className="flex flex-wrap gap-3">
            {user ? (
              <Link href={routeForRole(workspace.role)}>
                <Button>Open {workspace.role} workspace</Button>
              </Link>
            ) : (
              <>
                <Link href="/login">
                  <Button>Sign in</Button>
                </Link>
                <Link href="/register">
                  <Button variant="secondary">Create Patient Account</Button>
                </Link>
              </>
            )}
          </div>
        </Card>

        <Card title="Workspace Routes (Phase 3 Targets)" subtitle="Isolated per workstream">
          <ul className="space-y-2 text-sm text-slate-700">
            <li>
              <Link className="text-brand-600 hover:underline" href="/patient/dashboard">
                /patient/dashboard
              </Link>{" "}
              — Member 3 (Patient Workspace)
            </li>
            <li>
              <Link className="text-brand-600 hover:underline" href="/caregiver/dashboard">
                /caregiver/dashboard
              </Link>{" "}
              — Member 3 (Caregiver Access)
            </li>
            <li>
              <Link className="text-brand-600 hover:underline" href="/doctor/dashboard">
                /doctor/dashboard
              </Link>{" "}
              — Member 4 (Doctor Workspace)
            </li>
            <li>
              <Link className="text-brand-600 hover:underline" href="/clinic/dashboard">
                /clinic/dashboard
              </Link>{" "}
              — Member 4 (Clinic Workspace)
            </li>
            <li>
              <Link className="text-brand-600 hover:underline" href="/pharmacy/dashboard">
                /pharmacy/dashboard
              </Link>{" "}
              — Member 4 (Pharmacy Workspace)
            </li>
          </ul>
        </Card>
      </div>
    </AppShell>
  );
}
