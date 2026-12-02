import React from "react";
import { Instrument_Sans, Newsreader } from "next/font/google";
import { WorkspaceRouteGuard } from "@/features/patient-dashboard";
import { CaregiverShell } from "@/features/caregiver-access";

const display = Newsreader({
  subsets: ["latin"],
  variable: "--font-display",
  display: "swap",
  style: ["normal", "italic"],
});
const sans = Instrument_Sans({ subsets: ["latin"], variable: "--font-sans", display: "swap" });

/** Caregiver workspace: same design system as the patient workspace, caregiver role required. */
export default function CaregiverLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className={`${display.variable} ${sans.variable} font-[family-name:var(--font-sans),ui-sans-serif,system-ui,sans-serif]`}>
      <WorkspaceRouteGuard requiredRole="caregiver">
        <CaregiverShell>{children}</CaregiverShell>
      </WorkspaceRouteGuard>
    </div>
  );
}
