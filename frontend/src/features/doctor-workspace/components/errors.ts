import { WaselCareApiError } from "@/lib/api-client/client";

const FRIENDLY: Record<string, string> = {
  ACCESS_DENIED_RELATIONSHIP: "You have no active care relationship or share grant for this patient.",
  CONSENT_REVOKED_OR_EXPIRED: "The patient's consent for you has been revoked or has expired.",
  ACCESS_DENIED_ROLE: "Your active role cannot do this. Check the workspace you selected.",
};

export function apiErrorMessage(err: unknown, fallback = "Something went wrong."): string {
  if (err instanceof WaselCareApiError) return FRIENDLY[err.code] ?? err.message;
  return fallback;
}
