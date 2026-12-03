"use client";

import { useMemo } from "react";
import { createLivePharmacyApi, type PharmacyApi } from "@/features/pharmacy-workspace/api";
import { createMockPharmacyApi } from "@/features/pharmacy-workspace/mocks";
import { useAuth } from "@/lib/auth/auth-context";

/** `NEXT_PUBLIC_USE_MOCKS=true` switches to the labelled MOCK_ADAPTER. */
export function usePharmacyApi(): PharmacyApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () =>
      process.env.NEXT_PUBLIC_USE_MOCKS === "true"
        ? createMockPharmacyApi()
        : createLivePharmacyApi(getApiContext()),
    [getApiContext],
  );
}
