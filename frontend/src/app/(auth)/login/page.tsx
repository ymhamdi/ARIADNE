"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { Alert, Button, Card } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import { useAuth } from "@/lib/auth/auth-context";

const DEMO_ORG_ACCOUNTS = [
  {
    label: "Doctor / Clinician",
    name: "Dr. Amira Benali",
    org: "Demo Hope Clinic",
    email: "dr.amira@waselcare.test",
    roleRoute: "/doctor/dashboard",
  },
  {
    label: "Clinic Staff",
    name: "Nadia Clinic Staff",
    org: "Demo Hope Clinic",
    email: "clinic.nadia@waselcare.test",
    roleRoute: "/clinic/dashboard",
  },
  {
    label: "Pharmacist",
    name: "Karim Pharmacist",
    org: "Demo Med Pharmacy",
    email: "pharm.karim@waselcare.test",
    roleRoute: "/pharmacy/dashboard",
  },
] as const;

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(identifier, password);
      router.push("/context");
    } catch (err) {
      if (err instanceof WaselCareApiError) {
        setError(`${err.code}: ${err.message}`);
      } else {
        setError("Unable to sign in. Check API connectivity.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleQuickDemoLogin(email: string, roleRoute: string) {
    setError(null);
    setIdentifier(email);
    setPassword("StrongPass123!");
    setSubmitting(true);
    try {
      await login(email, "StrongPass123!");
      router.push(roleRoute);
    } catch (err) {
      if (err instanceof WaselCareApiError) {
        setError(`${err.code}: ${err.message}`);
      } else {
        setError("Unable to sign in with demo account. Check API connectivity.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell title="Sign in">
      <div className="mx-auto max-w-lg space-y-5">
        <Card title="Sign in to WaselCare" subtitle="Use synthetic development credentials only.">
          {error && (
            <Alert tone="danger" className="mb-4">
              {error}
            </Alert>
          )}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="mb-1 block text-sm font-medium text-stone-700" htmlFor="ident">
                Email or Phone
              </label>
              <input
                id="ident"
                type="text"
                autoComplete="username"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-brand-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/40"
                placeholder="dr.amira@waselcare.test"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-stone-700" htmlFor="pwd">
                Password
              </label>
              <input
                id="pwd"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-brand-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/40"
              />
            </div>
            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? "Signing in..." : "Sign in"}
            </Button>
          </form>
          <p className="mt-4 text-center text-sm text-stone-600">
            New patient?{" "}
            <Link href="/register" className="font-medium text-teal-800 hover:underline">
              Create an account
            </Link>
          </p>
        </Card>

        <Card
          title="Demo Organization & Portal Accounts"
          subtitle="Synthetic seeded accounts (password: StrongPass123!) for Clinician, Clinic Staff, and Pharmacist portals."
        >
          <div className="space-y-2.5">
            {DEMO_ORG_ACCOUNTS.map((acct) => (
              <div
                key={acct.email}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-stone-200 bg-stone-50/60 px-3.5 py-2.5"
              >
                <div>
                  <div className="text-sm font-medium text-stone-900">
                    {acct.label} · {acct.name}
                  </div>
                  <div className="text-xs text-stone-500">
                    {acct.email} · {acct.org}
                  </div>
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  disabled={submitting}
                  onClick={() => handleQuickDemoLogin(acct.email, acct.roleRoute)}
                >
                  Sign in as {acct.label.split(" ")[0]}
                </Button>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
