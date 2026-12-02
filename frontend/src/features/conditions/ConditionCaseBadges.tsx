import React from "react";
import { Badge } from "@/components/ui";
import type {
  ConditionCaseStatus,
  ConditionModuleType,
} from "@/features/conditions/types";

export interface ConditionBadgeItem {
  id: string;
  module_type: ConditionModuleType;
  status: ConditionCaseStatus;
}

const MODULE_LABEL: Record<ConditionModuleType, string> = {
  cancer: "Oncology",
  diabetes: "Diabetes",
};

const STATUS_TONE: Record<ConditionCaseStatus, "info" | "success" | "neutral"> = {
  active: "info",
  remission: "success",
  inactive: "neutral",
  closed: "neutral",
};

export function ConditionCaseBadges({ cases }: { cases: ConditionBadgeItem[] }) {
  if (cases.length === 0) {
    return (
      <span className="text-xs text-slate-500">No specialist condition cases registered.</span>
    );
  }

  return (
    <div className="flex flex-wrap gap-2" aria-label="Active condition cases">
      {cases.map((item) => (
        <Badge key={item.id} tone={STATUS_TONE[item.status]}>
          {MODULE_LABEL[item.module_type]} · {item.status}
        </Badge>
      ))}
    </div>
  );
}
