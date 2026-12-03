"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "@/lib/auth/auth-context";
import { USE_MOCKS } from "@/features/patient-dashboard";
import {
  createLiveCaregiverPortalApi,
  createLiveSharingApi,
  type CaregiverPortalApi,
  type SharingApi,
} from "@/features/caregiver-access/api";
import { createMockCaregiverPortalApi, createMockSharingApi } from "@/features/caregiver-access/mocks";
import type {
  AccessEventDTO,
  AccessGrantDTO,
  CaregiverInvitationCreate,
  CaregiverInvitationDTO,
  CaregiverPatientLinkDTO,
} from "@/features/caregiver-access/types";

export function useSharingApi(): SharingApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () => (USE_MOCKS ? createMockSharingApi() : createLiveSharingApi(getApiContext())),
    [getApiContext],
  );
}

export function useCaregiverPortalApi(): CaregiverPortalApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () => (USE_MOCKS ? createMockCaregiverPortalApi() : createLiveCaregiverPortalApi(getApiContext())),
    [getApiContext],
  );
}

export type Loadable<T> =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "ready"; data: T };

function useLoadable<T>(load: () => Promise<T>) {
  const [state, setState] = useState<Loadable<T>>({ status: "loading" });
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

/** Patient side: caregiver grants, invitations created in this session, and recent access. */
export function useSharing(api: SharingApi, patientId: string) {
  const loadGrants = useCallback(
    async () => (await api.listGrants(patientId)).filter((g) => g.grant_type === "caregiver_delegation"),
    [api, patientId],
  );
  const loadHistory = useCallback(() => api.listAccessHistory(patientId, 20), [api, patientId]);
  const grants = useLoadable<AccessGrantDTO[]>(loadGrants);
  const history = useLoadable<AccessEventDTO[]>(loadHistory);
  /** No endpoint lists pending invitations yet, so only those created now are shown. */
  const [invitations, setInvitations] = useState<CaregiverInvitationDTO[]>([]);
  const setGrants = grants.setState;

  const revoke = useCallback(
    async (grantId: string) => {
      const updated = await api.revokeGrant(patientId, grantId);
      setGrants((s) =>
        s.status === "ready" ? { ...s, data: s.data.map((g) => (g.id === updated.id ? updated : g)) } : s,
      );
      return updated;
    },
    [api, patientId, setGrants],
  );

  const invite = useCallback(
    async (body: CaregiverInvitationCreate) => {
      const created = await api.inviteCaregiver(patientId, body);
      setInvitations((list) => [created.invitation, ...list]);
      return created;
    },
    [api, patientId],
  );

  return {
    grants: grants.state,
    history: history.state,
    invitations,
    retryGrants: grants.retry,
    retryHistory: history.retry,
    revoke,
    invite,
  };
}

/** Caregiver side: patients who shared access with the signed-in caregiver. */
export function useCaregiverLinks(api: CaregiverPortalApi) {
  const load = useCallback(() => api.listMyPatients(), [api]);
  const { state, retry } = useLoadable<CaregiverPatientLinkDTO[]>(load);
  return { state, retry };
}
