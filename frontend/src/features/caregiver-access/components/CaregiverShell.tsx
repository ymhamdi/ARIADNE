"use client";

import React from "react";
import { HeartHandshake } from "lucide-react";
import { PatientShell, type PatientNavItem } from "@/features/patient-dashboard";

/** Defined in a client module: icon components cannot be passed from a server layout. */
export const CAREGIVER_NAV_ITEMS: readonly PatientNavItem[] = [
  { href: "/caregiver/dashboard", label: "People you help", icon: HeartHandshake },
];

/** Same frame as the patient workspace, with the caregiver's own navigation. */
export function CaregiverShell({ children }: { children: React.ReactNode }) {
  return (
    <PatientShell caption="Caregiver" navItems={CAREGIVER_NAV_ITEMS}>
      {children}
    </PatientShell>
  );
}
