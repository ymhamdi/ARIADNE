import { WaselCareApiError } from "@/lib/api-client/client";

export interface ApiErrorView {
  tone: "warning" | "danger";
  title: string;
  message: string;
}

/** Turns a contract error (docs/contracts/error-handling.md) into patient-friendly copy. */
export function describeApiError(err: unknown): ApiErrorView {
  if (err instanceof WaselCareApiError) {
    switch (err.code) {
      case "AUTH_TOKEN_MISSING":
      case "AUTH_TOKEN_INVALID":
        return {
          tone: "warning",
          title: "Session expired",
          message: "Please sign in again to continue.",
        };
      case "CONSENT_REVOKED_OR_EXPIRED":
        return {
          tone: "warning",
          title: "Access ended",
          message: "The access grant for this record has been revoked or has expired.",
        };
      case "ACCESS_DENIED_ROLE":
        return {
          tone: "warning",
          title: "Wrong workspace",
          message: "Your active role cannot open this page. Switch to your patient workspace.",
        };
      case "ACCESS_DENIED_RELATIONSHIP":
      case "ACCESS_DENIED_SCOPE":
        return {
          tone: "warning",
          title: "Access restricted",
          message: "You are not allowed to view this information.",
        };
      default:
        break;
    }
    if (err.status === 404) {
      return { tone: "warning", title: "Not found", message: "This record could not be found." };
    }
    const ref = err.requestId ? ` Reference: ${err.requestId}.` : "";
    return {
      tone: "danger",
      title: "Something went wrong",
      message: `The information could not be loaded right now.${ref}`,
    };
  }
  return {
    tone: "danger",
    title: "Something went wrong",
    message: "The information could not be loaded. Check your connection and try again.",
  };
}
