import React from "react";
import { Badge } from "@/components/ui/Badge";
import type { AIOutputStatus, VerificationStatus } from "@/lib/types/contracts";

const VERIFICATION_META: Record<
  VerificationStatus,
  { label: string; tone: "success" | "info" | "neutral" | "warning" | "danger" }
> = {
  clinician_verified: { label: "Clinician Verified", tone: "success" },
  patient_confirmed: { label: "Patient Confirmed", tone: "info" },
  self_reported: { label: "Self-Reported", tone: "neutral" },
  ai_extracted: { label: "AI Extracted — Review Needed", tone: "warning" },
  rejected: { label: "Rejected", tone: "danger" },
};

const AI_META: Record<
  AIOutputStatus,
  { label: string; tone: "warning" | "success" | "danger" }
> = {
  draft: { label: "AI Draft — Requires Review", tone: "warning" },
  needs_review: { label: "AI Output — Needs Review", tone: "warning" },
  approved: { label: "Human Approved AI Output", tone: "success" },
  rejected: { label: "Rejected AI Output", tone: "danger" },
};

export function ProvenanceBadge({ status }: { status: VerificationStatus }) {
  const meta = VERIFICATION_META[status];
  return <Badge tone={meta.tone}>{meta.label}</Badge>;
}

export function AIStatusBadge({ status }: { status: AIOutputStatus }) {
  const meta = AI_META[status];
  return <Badge tone={meta.tone}>{meta.label}</Badge>;
}
