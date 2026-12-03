import React from "react";
import { WorkspaceRouteGuard } from "@/features/patient-dashboard";

/**
 * Waits for the saved session, so a full page load never sends a request without it, then sends
 * signed-out visitors to the sign-in page and other roles to the workspace picker. UX only: the
 * server enforces every permission (AGENTS.md rule 6).
 */
export default function ClinicLayout({ children }: { children: React.ReactNode }) {
  return <WorkspaceRouteGuard requiredRole="clinic_staff">{children}</WorkspaceRouteGuard>;
}
