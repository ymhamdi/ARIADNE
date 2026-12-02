import React from "react";
import { Badge, Card } from "@/components/ui";
import {
  ConditionCaseBadges,
  type ConditionBadgeItem,
} from "@/features/conditions/ConditionCaseBadges";
import type { ConditionModuleType, ConditionSlotProps } from "@/features/conditions/types";

export type ConditionSlotRenderer = React.ComponentType<ConditionSlotProps>;
export type ConditionSlotRegistry = Partial<Record<ConditionModuleType, ConditionSlotRenderer>>;

const MODULE_META: Record<ConditionModuleType, { title: string; subtitle: string }> = {
  cancer: {
    title: "Oncology Care Module",
    subtitle: "Treatment plans, cycles, sessions, and symptom logs (Member 5)",
  },
  diabetes: {
    title: "Diabetes Care Module",
    subtitle: "Glucose trends, HbA1c history, and monitoring targets (Member 7)",
  },
};

export function ConditionSlotPanel({
  patientId,
  caseId,
  moduleType,
  viewerMode,
  canEdit,
  renderers,
}: ConditionSlotProps & { renderers?: ConditionSlotRegistry }) {
  const RegisteredWidget = renderers?.[moduleType];
  if (RegisteredWidget) {
    return (
      <RegisteredWidget
        patientId={patientId}
        caseId={caseId}
        moduleType={moduleType}
        viewerMode={viewerMode}
        canEdit={canEdit}
      />
    );
  }

  const meta = MODULE_META[moduleType];
  return (
    <Card
      title={meta.title}
      subtitle={meta.subtitle}
      action={<Badge tone="neutral">Module slot ready</Badge>}
    >
      <p className="text-sm text-slate-600">
        Condition case <code className="text-xs">{caseId}</code> is active for this patient (
        {viewerMode} view). Specialist panel content will render automatically when the{" "}
        <strong>{moduleType}</strong> feature plugin is connected.
      </p>
    </Card>
  );
}

export interface ConditionModulesSlotProps {
  patientId: string;
  cases: ConditionBadgeItem[];
  viewerMode: "patient" | "clinician" | "caregiver";
  canEdit?: boolean;
  renderers?: ConditionSlotRegistry;
}

export function ConditionModulesSlot({
  patientId,
  cases,
  viewerMode,
  canEdit = false,
  renderers,
}: ConditionModulesSlotProps) {
  return (
    <div className="space-y-4">
      <ConditionCaseBadges cases={cases} />
      {cases.map((item) => (
        <ConditionSlotPanel
          key={item.id}
          patientId={patientId}
          caseId={item.id}
          moduleType={item.module_type}
          viewerMode={viewerMode}
          canEdit={canEdit && item.status !== "closed"}
          renderers={renderers}
        />
      ))}
    </div>
  );
}
