"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "@/lib/auth/auth-context";
import { USE_MOCKS } from "@/features/patient-dashboard";
import { createLiveMedicationsApi, type MedicationsApi } from "@/features/patient-medications/api";
import { createMockMedicationsApi } from "@/features/patient-medications/mocks";
import type {
  MedicationStatementCreate,
  MedicationStatementDTO,
  PrescriptionDTO,
} from "@/features/patient-medications/types";

export function useMedicationsApi(): MedicationsApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () => (USE_MOCKS ? createMockMedicationsApi() : createLiveMedicationsApi(getApiContext())),
    [getApiContext],
  );
}

export type ListState<T> =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "ready"; items: T[] };

function useList<T>(load: () => Promise<T[]>) {
  const [state, setState] = useState<ListState<T>>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    load().then(
      (items) => {
        if (!cancelled) setState({ status: "ready", items });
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

/** Medicines and prescriptions load separately, so one failing does not hide the other. */
export function useMedications(api: MedicationsApi, patientId: string) {
  const loadMeds = useCallback(() => api.listMedications(patientId), [api, patientId]);
  const loadRx = useCallback(() => api.listPrescriptions(patientId), [api, patientId]);
  const meds = useList<MedicationStatementDTO>(loadMeds);
  const prescriptions = useList<PrescriptionDTO>(loadRx);
  const setMeds = meds.setState;

  /** Adds a self-reported medicine and shows the server's record. Throws on failure. */
  const add = useCallback(
    async (body: MedicationStatementCreate) => {
      const created = await api.addMedication(patientId, body);
      setMeds((s) => (s.status === "ready" ? { ...s, items: [created, ...s.items] } : s));
      return created;
    },
    [api, patientId, setMeds],
  );

  return {
    medications: meds.state,
    prescriptions: prescriptions.state,
    retryMedications: meds.retry,
    retryPrescriptions: prescriptions.retry,
    add,
  };
}
