import React from "react";
import {
  Activity,
  CircleCheck,
  FileText,
  Gauge,
  ListChecks,
  PackageCheck,
  Pill,
  Sparkles,
  Stethoscope,
  CircleDot,
  type LucideIcon,
} from "lucide-react";
import type { VerificationStatus } from "@/lib/types/contracts";
import { PROVENANCE_STYLE } from "@/features/patient-dashboard";
import type { KnownTimelineEventType } from "@/features/timeline/types";

const EVENT_ICONS: Record<KnownTimelineEventType, LucideIcon> = {
  DocumentUploaded: FileText,
  FactConfirmed: CircleCheck,
  EncounterSigned: Stethoscope,
  PrescriptionIssued: Pill,
  MedicationDispensed: PackageCheck,
  CareTaskCreated: ListChecks,
  ConditionCaseActivated: Activity,
  ConditionMeasurementRecorded: Gauge,
  AIOutputReviewed: Sparkles,
};

export function eventIcon(eventType: string): LucideIcon {
  return EVENT_ICONS[eventType as KnownTimelineEventType] ?? CircleDot;
}

/** Circular node on the timeline rail: icon = what happened, ring = how trustworthy it is. */
export function EventNode({
  eventType,
  status,
  size = "md",
}: {
  eventType: string;
  status: VerificationStatus;
  size?: "sm" | "md";
}) {
  const Icon = eventIcon(eventType);
  const dims = size === "sm" ? "h-7 w-7 [&>svg]:h-3.5 [&>svg]:w-3.5" : "h-8 w-8 [&>svg]:h-4 [&>svg]:w-4";
  return (
    <span
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center rounded-full border-[1.5px] ${dims} ${PROVENANCE_STYLE[status].node}`}
    >
      <Icon strokeWidth={1.75} />
    </span>
  );
}
