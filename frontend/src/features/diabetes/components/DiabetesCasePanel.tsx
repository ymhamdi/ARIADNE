"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Alert, Badge, Card } from "@/components/ui";
import { useAuth } from "@/lib/auth/auth-context";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { ConditionSlotProps } from "@/lib/types/contracts";
import {
  createLiveDiabetesApi,
  diabetesMocksEnabled,
  type DiabetesApi,
} from "@/features/diabetes/api";
import { DiabetesFollowUps } from "@/features/diabetes/components/DiabetesFollowUps";
import { GlucoseLogger } from "@/features/diabetes/components/GlucoseLogger";
import { GlucoseTrendChart } from "@/features/diabetes/components/GlucoseTrendChart";
import { HbA1cHistory } from "@/features/diabetes/components/HbA1cHistory";
import { MonitoringPlanEditor } from "@/features/diabetes/components/MonitoringPlanEditor";
import { createMockDiabetesApi } from "@/features/diabetes/mocks";
import type {
  DiabetesCaseSnapshot,
  DiabetesProfileUpdate,
  GlucoseReadingCreate,
  TrendWindowDays,
} from "@/features/diabetes/types";

export interface DiabetesCasePanelProps extends ConditionSlotProps {
  /** Optional adapter injection for tests or storybook. */
  api?: DiabetesApi;
}

type LoadState =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "ready"; data: DiabetesCaseSnapshot };

const SUBTITLE: Record<ConditionSlotProps["viewerMode"], string> = {
  patient: "Your glucose log, trends, HbA1c history, and monitoring plan",
  clinician: "Glycemic trends, target ranges, and HbA1c history",
  caregiver: "Diabetes monitoring information shared with you by the patient",
};

const LOGGER_TITLE: Record<ConditionSlotProps["viewerMode"], string> = {
  patient: "Quick glucose log",
  caregiver: "Log a glucose reading on the patient's behalf",
  clinician: "Record a glucose reading (clinician entry)",
};

function LoadError({ error }: { error: unknown }) {
  if (error instanceof WaselCareApiError && error.status === 403) {
    return (
      <Alert tone="warning" title="Access restricted">
        Your current role or access grant does not include diabetes records for this patient.
      </Alert>
    );
  }
  if (error instanceof WaselCareApiError && error.status === 404) {
    return (
      <Alert tone="warning" title="Case not found">
        This diabetes case could not be found.
      </Alert>
    );
  }
  const requestId = error instanceof WaselCareApiError ? error.requestId : undefined;
  return (
    <Alert tone="danger" title="Diabetes records unavailable">
      The records could not be loaded right now.{requestId ? ` Reference: ${requestId}.` : ""}
    </Alert>
  );
}

function DiabetesCasePanelView({
  caseId,
  viewerMode,
  canEdit,
  api,
}: DiabetesCasePanelProps & { api: DiabetesApi }) {
  const [windowDays, setWindowDays] = useState<TrendWindowDays>(14);
  const [state, setState] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    api
      .loadCase(caseId, windowDays)
      .then((data) => {
        if (!cancelled) setState({ status: "ready", data });
      })
      .catch((error: unknown) => {
        if (!cancelled) setState({ status: "error", error });
      });
    return () => {
      cancelled = true;
    };
  }, [api, caseId, windowDays]);

  const handleLogGlucose = useCallback(
    async (payload: GlucoseReadingCreate) => {
      await api.createGlucoseReading(caseId, payload);
      const refreshed = await api.loadCase(caseId, windowDays);
      setState({ status: "ready", data: refreshed });
    },
    [api, caseId, windowDays],
  );

  const handleSaveProfile = useCallback(
    async (payload: DiabetesProfileUpdate) => {
      await api.updateProfile(caseId, payload);
      const refreshed = await api.loadCase(caseId, windowDays);
      setState({ status: "ready", data: refreshed });
    },
    [api, caseId, windowDays],
  );

  return (
    <Card
      title="Diabetes care"
      subtitle={SUBTITLE[viewerMode]}
      action={
        <div className="flex flex-wrap gap-2">
          <Badge tone="info">Diabetes case</Badge>
          {api.isMock && <Badge tone="warning">Synthetic mock data</Badge>}
        </div>
      }
    >
      {state.status === "loading" && (
        <p role="status" className="text-sm text-slate-600">
          Loading diabetes records…
        </p>
      )}
      {state.status === "error" && <LoadError error={state.error} />}
      {state.status === "ready" && (
        <div className="space-y-6">
          <MonitoringPlanEditor
            profile={state.data.profile}
            isClinicianEditor={viewerMode === "clinician" && canEdit}
            onSaveProfile={handleSaveProfile}
          />
          <GlucoseTrendChart
            readings={state.data.readings}
            trends={state.data.trends}
            windowDays={windowDays}
            onWindowChange={setWindowDays}
          />
          <GlucoseLogger
            readings={state.data.readings}
            canLog={canEdit}
            formTitle={LOGGER_TITLE[viewerMode]}
            onSubmit={handleLogGlucose}
          />
          <HbA1cHistory records={state.data.hba1c} />
          <DiabetesFollowUps followUps={state.data.followUps} symptoms={state.data.symptoms} />
          <p className="border-t border-slate-100 pt-3 text-xs text-slate-500">
            Monitoring and coordination view only. Target ranges and monitoring plans are
            clinician-defined; this module never recommends or adjusts insulin or medication doses.
          </p>
        </div>
      )}
    </Card>
  );
}

function LiveDiabetesCasePanel(props: ConditionSlotProps) {
  const { getApiContext } = useAuth();
  const api = useMemo(() => createLiveDiabetesApi(getApiContext()), [getApiContext]);
  return <DiabetesCasePanelView {...props} api={api} />;
}

function MockDiabetesCasePanel(props: ConditionSlotProps) {
  const reporterRole = props.viewerMode;
  const api = useMemo(() => createMockDiabetesApi({ reporterRole }), [reporterRole]);
  return <DiabetesCasePanelView {...props} api={api} />;
}

/**
 * Pluggable Diabetes condition panel implementing `ConditionSlotProps`
 * (docs/contracts/shared-schemas.md). Mounted by Member 1's `<ConditionModulesSlot />`.
 */
export function DiabetesCasePanel(props: DiabetesCasePanelProps) {
  if (props.moduleType !== "diabetes") {
    return (
      <Alert tone="warning">
        DiabetesCasePanel received a non-diabetes case ({props.moduleType}); nothing to display.
      </Alert>
    );
  }
  if (props.api) return <DiabetesCasePanelView {...props} api={props.api} />;
  if (diabetesMocksEnabled()) return <MockDiabetesCasePanel {...props} />;
  return <LiveDiabetesCasePanel {...props} />;
}
