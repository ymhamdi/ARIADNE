import React from "react";
import { Badge } from "@/components/ui";
import { TASK_STATUS_LABELS } from "@/features/care-coordination/components/format";
import type { CareTaskStatus } from "@/features/care-coordination/types";

const TONES: Record<CareTaskStatus, "neutral" | "info" | "success" | "warning" | "danger"> = {
  pending: "info",
  in_progress: "info",
  completed: "success",
  cancelled: "neutral",
  status_unknown: "warning",
};

export function TaskStatusBadge({ status }: { status: CareTaskStatus }) {
  return <Badge tone={TONES[status]}>{TASK_STATUS_LABELS[status]}</Badge>;
}
