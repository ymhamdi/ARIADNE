"use client";

import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogOut, Repeat } from "lucide-react";
import { useAuth } from "@/lib/auth/auth-context";

/** Readable names for the active role. The chip is context, not a status, so it never uses a status badge. */
const ROLE_NAMES: Record<string, string> = {
  clinician: "Clinician",
  clinic_staff: "Clinic staff",
  pharmacist: "Pharmacist",
  patient: "Patient",
  caregiver: "Caregiver",
  admin: "Administrator",
};

/** Header actions: 40px targets on phones (icon only, named for screen readers), labelled from `sm`. */
const ACTION =
  "inline-flex h-10 min-w-10 items-center justify-center gap-1.5 rounded-lg px-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/60 focus-visible:ring-offset-2 focus-visible:ring-offset-[#F5F2EC] sm:h-9 sm:px-3";

interface AppShellProps {
  title: string;
  children: React.ReactNode;
}

export function AppShell({ title, children }: AppShellProps) {
  const router = useRouter();
  const { user, workspace, logout } = useAuth();

  return (
    <div className="flex min-h-screen flex-col bg-[#F5F2EC] text-stone-900 antialiased">
      <header className="sticky top-0 z-30 border-b border-stone-200/80 bg-[#F5F2EC]/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-x-4 gap-y-2 px-4 py-3 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Link
              href="/"
              className="flex items-center gap-2.5 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/60"
            >
              <svg aria-hidden="true" viewBox="0 0 28 28" className="h-7 w-7 text-brand-600">
                <circle cx="14" cy="14" r="13" fill="currentColor" opacity="0.1" />
                <path
                  d="M6 17.5c2.5-6 6-8.5 8.5-6.5s-1 6.5 2 7 4.5-4.5 5.5-8"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                />
                <circle cx="22" cy="10" r="1.6" fill="currentColor" />
              </svg>
              <span className="font-[family-name:var(--font-display),ui-serif,Georgia,serif] text-[1.3rem] font-semibold tracking-[0.06em] text-stone-900">
                ARIADNE
              </span>
            </Link>
            <span className="min-w-0 truncate border-l border-stone-300 pl-3 text-sm font-medium text-stone-600">
              {title}
            </span>
          </div>

          <div className="flex items-center gap-1.5 sm:gap-2">
            {user ? (
              <>
                <span className="hidden max-w-[16rem] truncate rounded-md border border-stone-200 bg-white px-2.5 py-1 text-xs font-medium text-stone-700 md:inline-block">
                  {ROLE_NAMES[workspace.role] ?? workspace.role}
                  {workspace.organizationName ? ` · ${workspace.organizationName}` : ""}
                </span>
                <Link href="/context" aria-label="Switch role" className={`${ACTION} border border-stone-300 bg-white text-stone-800 hover:bg-stone-50`}>
                  <Repeat aria-hidden="true" className="h-4 w-4 sm:h-3.5 sm:w-3.5" strokeWidth={1.75} />
                  <span className="hidden sm:inline">Switch role</span>
                </Link>
                <button
                  type="button"
                  aria-label="Sign out"
                  className={`${ACTION} text-stone-700 hover:bg-stone-900/5`}
                  onClick={() => {
                    logout();
                    router.push("/login");
                  }}
                >
                  <LogOut aria-hidden="true" className="h-4 w-4 sm:h-3.5 sm:w-3.5" strokeWidth={1.75} />
                  <span className="hidden sm:inline">Sign out</span>
                </button>
              </>
            ) : (
              <Link href="/login" className={`${ACTION} bg-brand-600 px-3 text-white hover:bg-brand-700`}>
                Sign in
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">
        <h1 className="sr-only">{title}</h1>
        {children}
      </main>

      <footer className="border-t border-stone-200/70 bg-stone-50/60 px-4 py-4 text-center text-xs text-stone-500">
        ARIADNE · Role-based healthcare coordination · AI outputs remain drafts until reviewed by a
        human.
      </footer>
    </div>
  );
}
