"use client";

import { useMemo } from "react";
import {
  createLiveCoordinationApi,
  createMockCoordinationApi,
  type CoordinationApi,
} from "@/features/care-coordination";
import { createLiveDoctorWorkspaceApi, type DoctorWorkspaceApi } from "@/features/doctor-workspace/api";
import { createMockDoctorWorkspaceApi } from "@/features/doctor-workspace/mocks";
import { useAuth } from "@/lib/auth/auth-context";

/** `NEXT_PUBLIC_USE_MOCKS=true` switches every adapter to its labelled MOCK_ADAPTER. */
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

export function useDoctorWorkspaceApi(): DoctorWorkspaceApi {
  const { getApiContext, user, workspace } = useAuth();
  const prescriberName = user?.display_name ?? null;
  const { organizationName } = workspace;
  return useMemo(
    () =>
      USE_MOCKS
        ? createMockDoctorWorkspaceApi()
        : createLiveDoctorWorkspaceApi(getApiContext(), { prescriberName, organizationName }),
    [getApiContext, prescriberName, organizationName],
  );
}

export function useClinicianCoordinationApi(): CoordinationApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () =>
      USE_MOCKS
        ? createMockCoordinationApi({ viewer: "clinician" })
        : createLiveCoordinationApi(getApiContext()),
    [getApiContext],
  );
}
