"use client";

import { useMemo } from "react";
import {
  createLiveCoordinationApi,
  createMockCoordinationApi,
  type CoordinationApi,
} from "@/features/care-coordination";
import { createLiveClinicApi, type ClinicApi } from "@/features/clinic-workspace/api";
import { createMockClinicApi } from "@/features/clinic-workspace/mocks";
import { useAuth } from "@/lib/auth/auth-context";

/** `NEXT_PUBLIC_USE_MOCKS=true` switches every adapter to its labelled MOCK_ADAPTER. */
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

export function useClinicApi(): ClinicApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () => (USE_MOCKS ? createMockClinicApi() : createLiveClinicApi(getApiContext())),
    [getApiContext],
  );
}

export function useClinicCoordinationApi(): CoordinationApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () =>
      USE_MOCKS
        ? // Clinic staff may book appointments like clinicians (server rule); the mock's viewer
          // setting only gates which authoring calls it accepts.
          createMockCoordinationApi({ viewer: "clinician" })
        : createLiveCoordinationApi(getApiContext()),
    [getApiContext],
  );
}
