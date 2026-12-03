"use client";

import React from "react";
import { useAuth } from "@/lib/auth/auth-context";

/**
 * Waits until `AuthProvider` has restored the saved session, so a full page load never sends a
 * request without it. The server still enforces every permission (AGENTS.md rule 6).
 */
export default function PharmacyLayout({ children }: { children: React.ReactNode }) {
  const { isReady } = useAuth();
  if (!isReady) {
    return (
      <p role="status" className="p-6 text-sm text-slate-500">
        Checking your session…
      </p>
    );
  }
  return <>{children}</>;
}
