"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { FolderOpen, History, House, ListChecks, Pill, Sparkles, Users, type LucideIcon } from "lucide-react";
import { FOCUS } from "@/features/patient-dashboard/components/workspace/tokens";

export interface PatientNavItem {
  href: string;
  label: string;
  icon?: LucideIcon;
}

/** Only routes that exist are listed; each phase adds its own entry. */
export const PATIENT_NAV_ITEMS: readonly PatientNavItem[] = [
  { href: "/patient/dashboard", label: "Overview", icon: House },
  { href: "/patient/timeline", label: "Timeline", icon: History },
  { href: "/patient/documents", label: "Documents", icon: FolderOpen },
  { href: "/patient/medications", label: "Medicines", icon: Pill },
  { href: "/patient/care-tasks", label: "Care tasks", icon: ListChecks },
  { href: "/patient/assistant", label: "AI Assistant", icon: Sparkles },
  { href: "/patient/sharing", label: "Sharing", icon: Users },
];

export function PatientNav({
  items = PATIENT_NAV_ITEMS,
  className = "",
}: {
  items?: readonly PatientNavItem[];
  className?: string;
}) {
  const pathname = usePathname();

  return (
    <nav aria-label="Patient workspace" className={`-mb-px overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden ${className}`}>
      <ul className="flex gap-1 sm:gap-2">
        {items.map((item) => {
          const active = pathname === item.href || Boolean(pathname?.startsWith(`${item.href}/`));
          const Icon = item.icon;
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`group inline-flex h-12 items-center gap-2 whitespace-nowrap border-b-2 px-3 text-sm font-medium transition-colors duration-150 ${FOCUS} ${
                  active
                    ? "border-brand-600 text-stone-900"
                    : "border-transparent text-stone-500 hover:border-stone-300 hover:text-stone-800"
                }`}
              >
                {Icon && (
                  <Icon
                    aria-hidden="true"
                    className={`h-4 w-4 ${active ? "text-brand-600" : "text-stone-400 group-hover:text-stone-500"}`}
                    strokeWidth={1.75}
                  />
                )}
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
