"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { apiRequest, WaselCareApiError } from "@/lib/api-client/client";
import { useAuth } from "@/lib/auth/auth-context";
import { createLivePatientCoreApi, type PatientCoreApi } from "@/features/patient-dashboard/api";
import { createMockPatientCoreApi, SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard/mocks";

/** `NEXT_PUBLIC_USE_MOCKS=true` switches every patient adapter to its labelled MOCK_ADAPTER. */
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

/**
 * Which patient record the signed-in patient is looking at.
 */
export type PatientIdResolution =
  | { status: "resolved"; patientId: string; source: "mock" | "live" }
  | { status: "loading" }
  | {
      status: "missing_profile";
      defaultFirstName: string;
      defaultLastName: string;
      onCreateProfile: (firstName: string, lastName: string) => Promise<void>;
      onClaimProfile: (claimCode: string) => Promise<void>;
    }
  | { status: "error"; message: string }
  | { status: "unresolved"; reason: "integration_pending" };

export function resolvePatientId(useMocks: boolean): PatientIdResolution {
  if (useMocks) {
    return { status: "resolved", patientId: SYNTHETIC_PATIENT_IDS.patientId, source: "mock" };
  }
  return { status: "unresolved", reason: "integration_pending" };
}

function splitDisplayName(displayName: string | undefined): { first: string; last: string } {
  const parts = (displayName ?? "").trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return { first: "", last: "" };
  if (parts.length === 1) return { first: parts[0], last: "" };
  return { first: parts[0], last: parts.slice(1).join(" ") };
}

export function usePatientId(): PatientIdResolution {
  const { isReady, user, accessToken, workspace, getApiContext } = useAuth();
  const [liveState, setLiveState] = useState<
    | { kind: "loading" }
    | { kind: "resolved"; patientId: string }
    | { kind: "missing_profile" }
    | { kind: "error"; message: string }
  >({ kind: "loading" });

  useEffect(() => {
    if (USE_MOCKS) return;
    if (!isReady || !user || !accessToken || workspace.role !== "patient") {
      setLiveState({ kind: "loading" });
      return;
    }

    let cancelled = false;
    setLiveState({ kind: "loading" });
    apiRequest<{ patient: { id: string } }>("/patients/me", { method: "GET" }, getApiContext())
      .then((res) => {
        if (!cancelled) setLiveState({ kind: "resolved", patientId: res.patient.id });
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        if (err instanceof WaselCareApiError && err.status === 404) {
          setLiveState({ kind: "missing_profile" });
          return;
        }
        const message = err instanceof Error ? err.message : "Could not load your patient record.";
        setLiveState({ kind: "error", message });
      });

    return () => {
      cancelled = true;
    };
  }, [isReady, user, accessToken, workspace.role, getApiContext]);

  const onCreateProfile = useCallback(
    async (firstName: string, lastName: string) => {
      const created = await apiRequest<{ patient: { id: string } }>(
        "/patients",
        {
          method: "POST",
          body: JSON.stringify({
            first_name: firstName.trim(),
            last_name: lastName.trim(),
          }),
        },
        getApiContext(),
      );
      setLiveState({ kind: "resolved", patientId: created.patient.id });
    },
    [getApiContext],
  );

  const onClaimProfile = useCallback(
    async (claimCode: string) => {
      const claimed = await apiRequest<{ patient: { id: string } }>(
        "/patients/claim",
        {
          method: "POST",
          body: JSON.stringify({ claim_code: claimCode.trim() }),
        },
        getApiContext(),
      );
      setLiveState({ kind: "resolved", patientId: claimed.patient.id });
    },
    [getApiContext],
  );

  return useMemo(() => {
    if (USE_MOCKS) return resolvePatientId(true);
    if (liveState.kind === "resolved") {
      return { status: "resolved", patientId: liveState.patientId, source: "live" };
    }
    if (liveState.kind === "missing_profile") {
      const { first, last } = splitDisplayName(user?.display_name);
      return {
        status: "missing_profile",
        defaultFirstName: first,
        defaultLastName: last,
        onCreateProfile,
        onClaimProfile,
      };
    }
    if (liveState.kind === "error") {
      return { status: "error", message: liveState.message };
    }
    return { status: "loading" };
  }, [liveState, user?.display_name, onCreateProfile, onClaimProfile]);
}

export function usePatientCoreApi(): PatientCoreApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () => (USE_MOCKS ? createMockPatientCoreApi() : createLivePatientCoreApi(getApiContext())),
    [getApiContext],
  );
}
