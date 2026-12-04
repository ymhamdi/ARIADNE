"use client";

import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogOut, Repeat } from "lucide-react";
import { useAuth } from "@/lib/auth/auth-context";
import { PatientNav, type PatientNavItem } from "@/features/patient-dashboard/components/PatientNav";
import { CANVAS, DISPLAY, FOCUS } from "@/features/patient-dashboard/components/workspace/tokens";

/** The ARIADNE wordmark: a single thread line, after Ariadne's thread through the labyrinth. */
export function Wordmark({ caption }: { caption?: string }) {
  return (
    <Link href="/" className={`flex items-center gap-2.5 rounded-md ${FOCUS}`}>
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
      <span className={`${DISPLAY} text-[1.35rem] font-semibold tracking-[0.06em] text-stone-900`}>ARIADNE</span>
      {caption && (
        <span className="hidden border-l border-stone-300 pl-2.5 text-xs font-medium text-stone-500 sm:inline">
          {caption}
        </span>
      )}
    </Link>
  );
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

function AccountControls() {
  const router = useRouter();
  const { user, logout } = useAuth();
  const iconButton = `inline-flex h-10 items-center gap-1.5 sm:h-9 rounded-lg px-2.5 text-sm text-stone-600 transition-colors hover:bg-stone-900/5 hover:text-stone-900 ${FOCUS}`;

  if (!user) {
    return (
      <Link href="/login" className={iconButton}>
        Sign in
      </Link>
    );
  }

  return (
    <div className="flex items-center gap-1">
      <span className="mr-1 hidden items-center gap-2 text-sm text-stone-700 lg:flex">
        <span aria-hidden="true" className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">
          {initials(user.display_name) || "?"}
        </span>
        <span className="max-w-[10rem] truncate">{user.display_name}</span>
      </span>
      <Link href="/context" className={iconButton} title="Switch role">
        <Repeat aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
        <span className="hidden sm:inline">Switch role</span>
      </Link>
      <button
        type="button"
        className={iconButton}
        onClick={() => {
          logout();
          router.push("/login");
        }}
      >
        <LogOut aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
        <span className="hidden sm:inline">Sign out</span>
      </button>
    </div>
  );
}

/**
 * Frame of the patient workspace: wordmark, integrated navigation, account controls, and the
 * standing safety notice. Built for the patient workspace rather than changing Member 1's shared
 * `AppShell`, which other workspaces still use.
 */
export function PatientShell({
  children,
  caption = "Patient",
  navItems,
}: {
  children: React.ReactNode;
  caption?: string;
  navItems?: readonly PatientNavItem[];
}) {
  return (
    <div className={`flex min-h-screen flex-col ${CANVAS} text-stone-900 antialiased`}>
      <header className="sticky top-0 z-30 border-b border-stone-200/80 bg-[#F5F2EC]/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 px-4 sm:px-6">
          <div className="flex h-14 items-center sm:h-16">
            <Wordmark caption={caption} />
          </div>
          <PatientNav items={navItems} className="order-last w-full md:order-none md:w-auto" />
          <div className="ml-auto flex h-14 items-center sm:h-16">
            <AccountControls />
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-12">{children}</main>

      <footer className="border-t border-stone-200/80">
        <div className="mx-auto flex max-w-6xl flex-col gap-1 px-4 py-5 text-xs text-stone-500 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>ARIADNE is a prototype, not a medical device. It does not diagnose or advise on treatment.</p>
          <p className="font-medium text-stone-700">
            Emergency in Tunisia: <span className="text-rose-700">190 (SAMU)</span>
          </p>
        </div>
      </footer>
    </div>
  );
}
