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
import type { DoctorWorkspaceApi } from "@/features/doctor-workspace/api";
import { ClinicalNoteEditor } from "@/features/doctor-workspace/components/ClinicalNoteEditor";
import { apiErrorMessage } from "@/features/doctor-workspace/components/errors";
import { PatientBrief } from "@/features/doctor-workspace/components/PatientBrief";
import { PrescriptionBuilder } from "@/features/doctor-workspace/components/PrescriptionBuilder";
import type { DoctorPatientBriefDTO } from "@/features/doctor-workspace/types";

type Tab = "overview" | "tasks" | "plans" | "note" | "prescription";
const TABS: Record<Tab, string> = {
  overview: "Overview",
  tasks: "Care tasks",
  plans: "Plans & referrals",
  note: "Consultation note",
  prescription: "Prescription",
};
const MODULE_LABELS = { cancer: "Oncology", diabetes: "Diabetes" } as const;

export interface DoctorPatientWorkspaceProps {
  patientId: string;
  api: DoctorWorkspaceApi;
  coordinationApi: CoordinationApi;
  initialTab?: Tab;
}

export function DoctorPatientWorkspace({
  patientId,
  api,
  coordinationApi,
  initialTab = "overview",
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
        <>
          <PatientBrief brief={brief} />
          <Card
            title="AI consultation preparation"
            action={<Badge tone="neutral">Coming from the AI module</Badge>}
          >
            <p className="text-sm text-slate-600">
              A cited pre-visit summary will appear here. AI text always stays a draft until you review
              it, and it is never signed or prescribed automatically.
            </p>
          </Card>
        </>
      )}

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
