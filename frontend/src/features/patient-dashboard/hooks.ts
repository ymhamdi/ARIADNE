"use client";

import { useMemo } from "react";
import { useAuth } from "@/lib/auth/auth-context";
import { createLivePatientCoreApi, type PatientCoreApi } from "@/features/patient-dashboard/api";
import { createMockPatientCoreApi, SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard/mocks";

/** `NEXT_PUBLIC_USE_MOCKS=true` switches every patient adapter to its labelled MOCK_ADAPTER. */
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

/**
 * Which patient record the signed-in patient is looking at.
 *
 * INTEGRATION BLOCKER D1: the contract has no way for a signed-in patient to learn their own
 * `patient_id` (no `/patients/me`, nothing in the auth session). Until Members 1/2 add one, live
 * mode reports `unresolved` instead of guessing an ID.
 */
export type PatientIdResolution =
  | { status: "resolved"; patientId: string; source: "mock" }
  | { status: "unresolved"; reason: "integration_pending" };

export function resolvePatientId(useMocks: boolean): PatientIdResolution {
  if (useMocks) {
    return { status: "resolved", patientId: SYNTHETIC_PATIENT_IDS.patientId, source: "mock" };
  }
  return { status: "unresolved", reason: "integration_pending" };
}

export function usePatientId(): PatientIdResolution {
  return useMemo(() => resolvePatientId(USE_MOCKS), []);
}

export function usePatientCoreApi(): PatientCoreApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () => (USE_MOCKS ? createMockPatientCoreApi() : createLivePatientCoreApi(getApiContext())),
    [getApiContext],
  );
}
