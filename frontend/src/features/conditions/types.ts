import type { ConditionSlotProps } from "@/lib/types/contracts";

export type ConditionModuleType = "cancer" | "diabetes";
export type ConditionCaseStatus = "active" | "remission" | "inactive" | "closed";

export interface ConditionCaseDTO {
  id: string;
  patient_id: string;
  module_type: ConditionModuleType;
  status: ConditionCaseStatus;
  lead_clinician_id?: string | null;
  lead_org_id?: string | null;
  opened_at: string;
  closed_at?: string | null;
}

export interface ConditionCaseCreateInput {
  module_type: ConditionModuleType;
  lead_clinician_id?: string | null;
  lead_org_id?: string | null;
}

export type { ConditionSlotProps };
