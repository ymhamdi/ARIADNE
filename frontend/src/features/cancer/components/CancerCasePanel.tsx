"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Alert, Badge, Card } from "@/components/ui";
import { cancerMocksEnabled, createLiveCancerApi, type CancerApi } from "@/features/cancer/api";
import { CycleSessionTracker } from "@/features/cancer/components/CycleSessionTracker";
import { FollowUpChecklist } from "@/features/cancer/components/FollowUpChecklist";
import { SymptomLogger } from "@/features/cancer/components/SymptomLogger";
import { TreatmentJourney } from "@/features/cancer/components/TreatmentJourney";
import { createMockCancerApi } from "@/features/cancer/mocks";
import type { CancerCaseSnapshot, CancerSymptomReportCreate } from "@/features/cancer/types";
import { WaselCareApiError } from "@/lib/api-client/client";
import { useAuth } from "@/lib/auth/auth-context";
import type { ConditionSlotProps } from "@/lib/types/contracts";

export interface CancerCasePanelProps extends ConditionSlotProps {
  /** Optional adapter injection (tests / storybook). Defaults to live API or MOCK_ADAPTER. */
  api?: CancerApi;
}

type LoadState =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "ready"; data: CancerCaseSnapshot };

const SUBTITLE: Record<ConditionSlotProps["viewerMode"], string> = {
  patient: "Your oncology treatment, side effects and follow-ups",
  clinician: "Oncology case overview",
  caregiver: "Oncology information shared with you by the patient",
};

const FORM_TITLE: Record<ConditionSlotProps["viewerMode"], string> = {
  patient: "Log a side effect",
  caregiver: "Log a side effect on the patient's behalf",
  clinician: "Record a side effect (clinician entry)",
};

function LoadError({ error }: { error: unknown }) {
  if (error instanceof WaselCareApiError && error.status === 403) {
    return (
      <Alert tone="warning" title="Access restricted">
        Your current role or access grant does not include oncology records for this patient.
      </Alert>
    );
  }
  if (error instanceof WaselCareApiError && error.status === 404) {
    return <Alert tone="warning" title="Case not found">This cancer case could not be found.</Alert>;
  }
  const requestId = error instanceof WaselCareApiError ? error.requestId : undefined;
  return (
    <Alert tone="danger" title="Oncology records unavailable">
      The records could not be loaded right now.{requestId ? ` Reference: ${requestId}.` : ""}
    </Alert>
  );
}

function CancerCasePanelView({ caseId, viewerMode, canEdit, api }: CancerCasePanelProps & { api: CancerApi }) {
  const [state, setState] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    api
      .loadCase(caseId)
      .then((data) => !cancelled && setState({ status: "ready", data }))
      .catch((error: unknown) => !cancelled && setState({ status: "error", error }));
    return () => {
      cancelled = true;
    };
  }, [api, caseId]);

  const handleSymptom = useCallback(
    async (body: CancerSymptomReportCreate) => {
      const created = await api.createSymptom(caseId, body);
      setState((prev) =>
        prev.status === "ready"
          ? { status: "ready", data: { ...prev.data, symptoms: [created, ...prev.data.symptoms] } }
          : prev,
      );
    },
    [api, caseId],
  );

  return (
    <Card
      title="Oncology care"
      subtitle={SUBTITLE[viewerMode]}
      action={
        <div className="flex flex-wrap gap-2">
          <Badge tone="info">Cancer case</Badge>
          {api.isMock && <Badge tone="warning">Synthetic mock data</Badge>}
        </div>
      }
    >
      {state.status === "loading" && (
        <p role="status" className="text-sm text-slate-600">
          Loading oncology records…
        </p>
      )}
      {state.status === "error" && <LoadError error={state.error} />}
      {state.status === "ready" && (
        <div className="space-y-6">
          <TreatmentJourney
            profile={state.data.profile}
            plans={state.data.plans}
            showClinicalRefs={viewerMode === "clinician"}
          />
          <CycleSessionTracker plans={state.data.plans} sessions={state.data.sessions} />
          <SymptomLogger
            symptoms={state.data.symptoms}
            canLog={canEdit}
            formTitle={FORM_TITLE[viewerMode]}
            onSubmit={handleSymptom}
          />
          <FollowUpChecklist followUps={state.data.followUps} />
          <p className="border-t border-slate-100 pt-3 text-xs text-slate-500">
            Treatment plans and sessions are entered by the oncology team. This panel does not
            recommend, schedule or change treatment.
          </p>
        </div>
      )}
    </Card>
  );
}

function LiveCancerCasePanel(props: ConditionSlotProps) {
  const { getApiContext } = useAuth();
  const api = useMemo(() => createLiveCancerApi(getApiContext()), [getApiContext]);
  return <CancerCasePanelView {...props} api={api} />;
}

function MockCancerCasePanel(props: ConditionSlotProps) {
  const reporterRole = props.viewerMode;
  const api = useMemo(() => createMockCancerApi({ reporterRole }), [reporterRole]);
  return <CancerCasePanelView {...props} api={api} />;
}

/**
 * Pluggable Cancer condition panel implementing `ConditionSlotProps`
 * (docs/contracts/shared-schemas.md). Mounted by Member 1's `<ConditionModulesSlot />`.
 */
export function CancerCasePanel(props: CancerCasePanelProps) {
  if (props.moduleType !== "cancer") {
    return (
      <Alert tone="warning">
        CancerCasePanel received a non-cancer case ({props.moduleType}); nothing to display.
      </Alert>
    );
  }
  if (props.api) return <CancerCasePanelView {...props} api={props.api} />;
  if (cancerMocksEnabled()) return <MockCancerCasePanel {...props} />;
  return <LiveCancerCasePanel {...props} />;
}
