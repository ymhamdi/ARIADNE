import { WaselCareApiError } from "@/lib/api-client/client";
import { describeApiError, type ApiErrorView } from "@/features/patient-dashboard";

/** Document-specific codes from docs/contracts/error-handling.md, then the shared mapping. */
export function describeDocumentError(err: unknown): ApiErrorView {
  if (err instanceof WaselCareApiError) {
    switch (err.code) {
      case "DOCUMENT_TOO_LARGE":
        return { tone: "warning", title: "File too large", message: "Documents can be up to 20 MB." };
      case "UNSUPPORTED_MEDIA_TYPE":
        return { tone: "warning", title: "File type not supported", message: "Upload a PDF, PNG or JPEG file." };
      case "INVALID_STATE_TRANSITION":
        return { tone: "warning", title: "Already reviewed", message: "This item has already been reviewed. Reload the page to see its current status." };
      case "SCHEMA_CONSTRAINT_FAILED":
      case "VALIDATION_ERROR":
        return { tone: "warning", title: "Check your entries", message: err.message };
      default:
        break;
    }
  }
  return describeApiError(err);
}
