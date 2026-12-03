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

/** The endpoint returns at most 100 events per call. */
const HISTORY_FETCHED = 100;
const HISTORY_SHOWN = 20;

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

/** Patient side: caregiver grants, invitations waiting to be accepted, and recent access. */
export function useSharing(api: SharingApi, patientId: string) {
  const loadGrants = useCallback(
    async () => (await api.listGrants(patientId)).filter((g) => g.grant_type === "caregiver_delegation"),
    [api, patientId],
  );
  // Every page the patient opens is logged too and would push other people's access off the list.
  const loadHistory = useCallback(
    async () =>
      (await api.listAccessHistory(patientId, HISTORY_FETCHED))
        .filter((e) => e.actor_role !== "patient")
        .slice(0, HISTORY_SHOWN),
    [api, patientId],
  );
  const grants = useLoadable<AccessGrantDTO[]>(loadGrants);
  const history = useLoadable<AccessEventDTO[]>(loadHistory);
  const loadInvitations = useCallback(() => api.listPendingInvitations(patientId), [api, patientId]);
  const invitations = useLoadable<CaregiverInvitationDTO[]>(loadInvitations);
  const setGrants = grants.setState;
  const setInvitations = invitations.setState;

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
      setInvitations((s) => ({
        status: "ready",
        data: [created.invitation, ...(s.status === "ready" ? s.data : [])],
      }));
      return created;
    },
    [api, patientId, setInvitations],
  );

  const cancelInvitation = useCallback(
    async (invitationId: string) => {
      await api.cancelInvitation(patientId, invitationId);
      setInvitations((s) =>
        s.status === "ready" ? { ...s, data: s.data.filter((i) => i.id !== invitationId) } : s,
      );
    },
    [api, patientId, setInvitations],
  );

  return {
    grants: grants.state,
    history: history.state,
    invitations: invitations.state,
    retryGrants: grants.retry,
    retryHistory: history.retry,
    retryInvitations: invitations.retry,
    revoke,
    invite,
    cancelInvitation,
  };
}

/** Caregiver side: patients who shared access with the signed-in caregiver. */
export function useCaregiverLinks(api: CaregiverPortalApi) {
  const load = useCallback(() => api.listMyPatients(), [api]);
  const { state, retry } = useLoadable<CaregiverPatientLinkDTO[]>(load);
  return { state, retry };
}
