"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "@/lib/auth/auth-context";
import { USE_MOCKS } from "@/features/patient-dashboard/hooks";
import { createLiveCareApi, type CareApi } from "@/features/patient-dashboard/care/api";
import { createMockCareApi } from "@/features/patient-dashboard/care/mocks";
import type {
  AppointmentDTO,
  CareTaskDTO,
  CareTaskPatientUpdate,
} from "@/features/patient-dashboard/care/types";

export function useCareApi(): CareApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () => (USE_MOCKS ? createMockCareApi() : createLiveCareApi(getApiContext())),
    [getApiContext],
  );
}

export type LoadState<T> =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "ready"; data: T };

/** Loads one list; a later response for an older request is ignored. */
function useLoad<T>(load: () => Promise<T>) {
  const [state, setState] = useState<LoadState<T>>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    load().then(
      (data) => {
        if (!cancelled) setState({ status: "ready", data });
      },
      (error: unknown) => {
        if (!cancelled) setState({ status: "error", error });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [load, attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { state, setState, retry };
}

/** Care tasks, with a status update that replaces the task with the server's answer. */
export function useCareTasks(api: CareApi, patientId: string) {
  const load = useCallback(() => api.listCareTasks(patientId), [api, patientId]);
  const { state, setState, retry } = useLoad<CareTaskDTO[]>(load);

  const update = useCallback(
    async (taskId: string, body: CareTaskPatientUpdate) => {
      const updated = await api.updateCareTask(taskId, body);
      setState((s) =>
        s.status === "ready" ? { ...s, data: s.data.map((t) => (t.id === updated.id ? updated : t)) } : s,
      );
      return updated;
    },
    [api, setState],
  );

  return { state, update, retry };
}

export function useAppointments(api: CareApi, patientId: string, upcoming = true) {
  const load = useCallback(() => api.listAppointments(patientId, { upcoming }), [api, patientId, upcoming]);
  const { state, retry } = useLoad<AppointmentDTO[]>(load);
  return { state, retry };
}
