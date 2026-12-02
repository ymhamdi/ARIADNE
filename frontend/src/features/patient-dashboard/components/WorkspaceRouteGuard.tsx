"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth/auth-context";
import type { ActorRole } from "@/lib/types/contracts";
import { USE_MOCKS } from "@/features/patient-dashboard/hooks";

export interface WorkspaceRouteGuardProps {
  /** The active role a user must have selected to see this route group. */
  requiredRole: ActorRole;
  children: React.ReactNode;
  /**
   * DEMO ONLY. Lets a signed-out visitor browse the route group while the synthetic
   * MOCK_ADAPTER is active, so the UI can be reviewed without a running backend.
   * Defaults to `NEXT_PUBLIC_USE_MOCKS`; it never applies to live data, where no request can
   * succeed without a session anyway (the server enforces access, AGENTS.md rule 6).
   */
  allowSignedOutDemo?: boolean;
}

type GuardDecision = "pending" | "login" | "switch_role" | "allow" | "demo";

export function guardDecision(
  isReady: boolean,
  signedIn: boolean,
  activeRole: ActorRole,
  requiredRole: ActorRole,
  allowSignedOutDemo = false,
): GuardDecision {
  if (!isReady) return "pending";
  if (!signedIn) return allowSignedOutDemo ? "demo" : "login";
  if (activeRole !== requiredRole) return "switch_role";
  return "allow";
}

/**
 * Client-side route guard for the `(patient)` and `(caregiver)` route groups.
 *
 * UX only: it keeps users out of screens their active context cannot use. The server enforces
 * every permission independently (AGENTS.md rule 6).
 */
export function WorkspaceRouteGuard({
  requiredRole,
  children,
  allowSignedOutDemo = USE_MOCKS,
}: WorkspaceRouteGuardProps) {
  const router = useRouter();
  const { isReady, user, workspace } = useAuth();
  const decision = guardDecision(isReady, user !== null, workspace.role, requiredRole, allowSignedOutDemo);

  useEffect(() => {
    if (decision === "login") router.replace("/login");
    else if (decision === "switch_role") router.replace("/context");
  }, [decision, router]);

  if (decision === "allow") return <>{children}</>;

  if (decision === "demo") {
    return (
      <>
        <div
          role="note"
          className="flex items-center justify-center gap-2 bg-stone-900 px-4 py-1.5 text-center text-[12px] text-stone-200"
        >
          <span aria-hidden="true" className="h-1.5 w-1.5 shrink-0 rounded-full bg-amber-400" />
          <span>
            <strong className="font-semibold text-white">Demo mode</strong> · not signed in ·
            synthetic data only
          </span>
        </div>
        {children}
      </>
    );
  }

  return (
    <div role="status" aria-live="polite" className="flex min-h-screen items-center justify-center bg-[#F5F2EC] text-sm text-stone-500">
      {decision === "pending" ? "Checking your session…" : "Redirecting…"}
    </div>
  );
}
