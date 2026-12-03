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
          title="ARIADNE — WaselCare"
          subtitle="Role-based healthcare coordination built on one longitudinal Patient Core."
        >
          <p className="mb-4 text-sm text-stone-600">
            Access your authorized workspace—whether managing your own health records, supporting a
            loved one, coordinating clinical care, or verifying prescriptions.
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

        <Card title="Actor Workspaces" subtitle="Permission-scoped per active role">
          <ul className="space-y-2.5 text-sm text-stone-700">
            <li>
              <Link className="font-medium text-brand-700 hover:underline" href="/patient/dashboard">
                /patient/dashboard
              </Link>{" "}
              — Patient longitudinal record, documents &amp; condition modules
            </li>
            <li>
              <Link className="font-medium text-brand-700 hover:underline" href="/caregiver/dashboard">
                /caregiver/dashboard
              </Link>{" "}
              — Delegated caregiver support view
            </li>
            <li>
              <Link className="font-medium text-brand-700 hover:underline" href="/doctor/dashboard">
                /doctor/dashboard
              </Link>{" "}
              — Clinician roster, brief, coordination &amp; AI assistant
            </li>
            <li>
              <Link className="font-medium text-brand-700 hover:underline" href="/clinic/dashboard">
                /clinic/dashboard
              </Link>{" "}
              — Clinic intake, provisional records &amp; scheduling
            </li>
            <li>
              <Link className="font-medium text-brand-700 hover:underline" href="/pharmacy/dashboard">
                /pharmacy/dashboard
              </Link>{" "}
              — Least-privilege prescription verification &amp; dispensing
            </li>
          </ul>
        </Card>
      </div>
    </AppShell>
  );
}
