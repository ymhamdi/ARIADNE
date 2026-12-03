"use client";

import React, { useEffect, useState } from "react";
import { Alert, Badge, Button, Card } from "@/components/ui";
import {
  CarePlanPanel,
  CareTaskBoard,
  CareTaskForm,
  ReferralPanel,
  type CarePlanDTO,
  type CoordinationApi,
} from "@/features/care-coordination";
import { ConditionSlotPanel, type ConditionSlotRegistry } from "@/features/conditions";
import { DiabetesCasePanel } from "@/features/diabetes";
import type { DoctorWorkspaceApi } from "@/features/doctor-workspace/api";
import { ClinicalNoteEditor } from "@/features/doctor-workspace/components/ClinicalNoteEditor";
import { apiErrorMessage } from "@/features/doctor-workspace/components/errors";
import { PatientBrief } from "@/features/doctor-workspace/components/PatientBrief";
import { PrescriptionBuilder } from "@/features/doctor-workspace/components/PrescriptionBuilder";
import type { DoctorPatientBriefDTO } from "@/features/doctor-workspace/types";

type Tab = "overview" | "tasks" | "plans" | "note" | "prescription" | "ai";
const TABS: Record<Tab, string> = {
  overview: "Overview",
  tasks: "Care tasks",
  plans: "Plans & referrals",
  note: "Consultation note",
  prescription: "Prescription",
  ai: "AI assistant",
};
const MODULE_LABELS = { cancer: "Oncology", diabetes: "Diabetes" } as const;

/**
 * Clinician widgets for condition records, keyed by module. Member 7's diabetes panel loads its own
 * data from `/condition-cases/{id}/diabetes/*` with the signed-in session, so it needs `AuthProvider`
 * (or `NEXT_PUBLIC_USE_MOCKS=true`). Member 5's cancer panel is added here once it is on `dev`; until
 * then Member 1's shared slot shows a neutral "module slot ready" card for oncology records.
 */
export const CLINICIAN_CONDITION_RENDERERS: ConditionSlotRegistry = {
  diabetes: DiabetesCasePanel,
};

export interface DoctorPatientWorkspaceProps {
  patientId: string;
  api: DoctorWorkspaceApi;
  coordinationApi: CoordinationApi;
  initialTab?: Tab;
  /** Condition widgets rendered in the brief through Member 1's `<ConditionSlotPanel />`. */
  conditionRenderers?: ConditionSlotRegistry;
  /**
   * Member 6's assistant (`<AIAssistantSlot />`), built by the page with the live API context.
   * Left out in mock mode, where the tab explains that the AI module needs the live backend.
   */
  aiAssistant?: React.ReactNode;
  /**
   * True while Member 6's backend still answers from its own synthetic stand-ins instead of this
   * patient's records. Shows a warning so sample output is never mistaken for the real record.
   */
  aiUsesSampleData?: boolean;
}

export function DoctorPatientWorkspace({
  patientId,
  api,
  coordinationApi,
  initialTab = "overview",
  conditionRenderers = CLINICIAN_CONDITION_RENDERERS,
  aiAssistant,
  aiUsesSampleData = false,
}: DoctorPatientWorkspaceProps) {
  const [brief, setBrief] = useState<DoctorPatientBriefDTO | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>(initialTab);
  const [taskRefresh, setTaskRefresh] = useState(0);
  const [plans, setPlans] = useState<CarePlanDTO[]>([]);

  useEffect(() => {
    let alive = true;
    setBrief(null);
    setError(null);
    api
      .getBrief(patientId)
      .then((b) => alive && setBrief(b))
      .catch((err) => alive && setError(apiErrorMessage(err, "The patient brief could not be loaded.")));
    return () => {
      alive = false;
    };
  }, [api, patientId]);

  const careTasksShared = brief !== null && brief.open_care_tasks !== null;
  useEffect(() => {
    // Plans feed the task form's "Care plan" select even before the Plans tab is opened.
    if (!careTasksShared) return;
    let alive = true;
    coordinationApi
      .listCarePlans(patientId)
      .then((list) => alive && setPlans(list))
      .catch(() => alive && setPlans([]));
    return () => {
      alive = false;
    };
  }, [careTasksShared, coordinationApi, patientId]);

  if (error) {
    return (
      <Alert tone="danger" title="Access to this patient">
        {error}
      </Alert>
    );
  }
  if (!brief) {
    return (
      <p className="text-sm text-slate-500" aria-live="polite">
        Loading patient brief…
      </p>
    );
  }

  const tasksInScope = brief.open_care_tasks !== null;
  const notShared = (
    <Alert tone="info" title="Care tasks are not shared with you">
      The patient&apos;s care tasks, plans and referrals are outside your care relationship or consent.
    </Alert>
  );

  return (
    <div className="space-y-4">
      <nav aria-label="Patient workspace sections" className="flex flex-wrap gap-2">
        {(Object.keys(TABS) as Tab[]).map((key) => (
          <Button
            key={key}
            size="sm"
            variant={tab === key ? "primary" : "secondary"}
            aria-pressed={tab === key}
            onClick={() => setTab(key)}
          >
            {TABS[key]}
          </Button>
        ))}
      </nav>

      {tab === "overview" && (
        <PatientBrief
          brief={brief}
          renderConditionSlot={(slot) => (
            <ConditionSlotPanel {...slot} renderers={conditionRenderers} />
          )}
        />
      )}

      {tab === "ai" &&
        (aiAssistant ? (
          <section aria-label="AI assistant" className="space-y-3">
            <p className="text-sm text-slate-600">
              Everything here is an AI draft built only from records you are allowed to see. Review it
              before relying on it; nothing is signed or prescribed automatically.
            </p>
            {aiUsesSampleData && (
              <Alert tone="warning" title="Sample data only">
                On this build the AI module does not read this patient&apos;s records yet: its answers
                come from built-in synthetic examples. Do not use them for this patient&apos;s care.
              </Alert>
            )}
            {aiAssistant}
          </section>
        ) : (
          <Card
            title="AI consultation preparation"
            action={<Badge tone="neutral">Not connected</Badge>}
          >
            <p className="text-sm text-slate-600">
              The AI assistant needs the live backend, so it is not available with mock data. When
              connected it prepares cited pre-visit summaries and handover drafts that stay drafts
              until you review them, and it never signs or prescribes anything.
            </p>
          </Card>
        ))}

      {tab === "tasks" &&
        (tasksInScope ? (
          <div className="grid gap-4 lg:grid-cols-2">
            <CareTaskBoard
              patientId={patientId}
              viewer="clinician"
              api={coordinationApi}
              refreshKey={taskRefresh}
            />
            <Card title="Add a follow-up task">
              <CareTaskForm
                patientId={patientId}
                api={coordinationApi}
                carePlans={plans}
                onCreated={() => setTaskRefresh((n) => n + 1)}
              />
            </Card>
          </div>
        ) : (
          notShared
        ))}

      {tab === "plans" &&
        (tasksInScope ? (
          <div className="grid gap-4 lg:grid-cols-2">
            <CarePlanPanel
              patientId={patientId}
              api={coordinationApi}
              canCreate
              conditionCases={brief.active_condition_cases.map((c) => ({
                id: c.id,
                label: `${MODULE_LABELS[c.module_type]} record`,
              }))}
              onChanged={setPlans}
            />
            <ReferralPanel
              patientId={patientId}
              api={coordinationApi}
              canCreate
              onTaskCreated={() => setTaskRefresh((n) => n + 1)}
            />
          </div>
        ) : (
          notShared
        ))}

      {tab === "note" && <ClinicalNoteEditor patientId={patientId} api={api} />}

      {tab === "prescription" && (
        <PrescriptionBuilder patientId={patientId} api={api} allergies={brief.allergies} />
      )}
    </div>
  );
}
