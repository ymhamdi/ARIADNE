"use client";

import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogOut, Repeat } from "lucide-react";
import { Badge, Button } from "@/components/ui";
import { useAuth } from "@/lib/auth/auth-context";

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
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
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
            <span className="hidden border-l border-stone-300 pl-3 text-sm font-medium text-stone-600 sm:inline">
              {title}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {user ? (
              <>
                <Badge tone="info">
                  {workspace.role}
                  {workspace.organizationName ? ` · ${workspace.organizationName}` : ""}
                </Badge>
                <Link href="/context">
                  <Button variant="secondary" size="sm">
                    <Repeat aria-hidden="true" className="mr-1.5 h-3.5 w-3.5" strokeWidth={1.75} />
                    Switch Role
                  </Button>
                </Link>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    logout();
                    router.push("/login");
                  }}
                >
                  <LogOut aria-hidden="true" className="mr-1.5 h-3.5 w-3.5" strokeWidth={1.75} />
                  Sign out
                </Button>
              </>
            ) : (
              <Link href="/login">
                <Button size="sm">Sign in</Button>
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">{children}</main>

      <footer className="border-t border-stone-200/70 bg-stone-50/60 py-4 text-center text-xs text-stone-500">
        ARIADNE · Role-based healthcare coordination · AI outputs remain drafts until reviewed by a
        human.
      </footer>
    </div>
  );
}
