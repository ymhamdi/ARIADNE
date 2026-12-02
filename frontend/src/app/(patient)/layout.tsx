import React from "react";
import { Instrument_Sans, Newsreader } from "next/font/google";
import { WorkspaceRouteGuard } from "@/features/patient-dashboard/components/WorkspaceRouteGuard";
import { PatientShell } from "@/features/patient-dashboard/components/workspace/PatientShell";

/** Editorial serif for titles and key figures. Self-hosted by next/font at build time. */
const display = Newsreader({
  subsets: ["latin"],
  variable: "--font-display",
  display: "swap",
  style: ["normal", "italic"],
});

/** Interface sans for everything else. */
const sans = Instrument_Sans({ subsets: ["latin"], variable: "--font-sans", display: "swap" });

export default function PatientLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className={`${display.variable} ${sans.variable} font-[family-name:var(--font-sans),ui-sans-serif,system-ui,sans-serif]`}>
      <WorkspaceRouteGuard requiredRole="patient">
        <PatientShell>{children}</PatientShell>
      </WorkspaceRouteGuard>
    </div>
  );
}
