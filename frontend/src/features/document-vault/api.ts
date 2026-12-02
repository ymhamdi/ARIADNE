/**
 * Document Vault API adapter (Member 3) — calls Member 2's endpoints from api-contracts.md
 * through Member 1's `apiRequest`. Request/response shapes are PROVISIONAL (see `types.ts`).
 */
import { apiRequest, WaselCareApiError, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import { patientPath } from "@/features/patient-dashboard";
import type {
  DocumentDTO,
  DocumentUploadAcceptedDTO,
  DocumentUploadInput,
  ExtractedFactDTO,
  FactReviewRequest,
} from "@/features/document-vault/types";

export interface DocumentVaultApi {
  /** True for the synthetic MOCK_ADAPTER — screens label mock data as such. */
  readonly isMock: boolean;
  /**
   * Whether the original file can be fetched for viewing. False for the live adapter until
   * blocker D7 is resolved: Member 1's `apiRequest` always parses JSON, so it cannot return the
   * authenticated file stream from `GET /documents/{id}/download`.
   */
  readonly canOpenOriginal: boolean;
  listDocuments(patientId: string): Promise<DocumentDTO[]>;
  uploadDocument(patientId: string, input: DocumentUploadInput): Promise<DocumentUploadAcceptedDTO>;
  listExtractions(documentId: string): Promise<ExtractedFactDTO[]>;
  reviewFact(factId: string, body: FactReviewRequest): Promise<ExtractedFactDTO>;
  openOriginal(documentId: string): Promise<Blob>;
}

const PAGE_LIMIT = 100;

/**
 * api-contracts.md §2 says list endpoints return the pagination envelope, but Member 2's
 * implemented Patient Core lists return plain arrays. Until the documents router exists, accept
 * either shape rather than guess.
 */
export function itemsOf<T>(body: PaginatedResponse<T> | T[]): T[] {
  return Array.isArray(body) ? body : body.items;
}

export function uploadFormData(input: DocumentUploadInput): FormData {
  const form = new FormData();
  form.append("file", input.file);
  form.append("document_type", input.document_type);
  if (input.title?.trim()) form.append("title", input.title.trim());
  if (input.document_date) form.append("document_date", input.document_date);
  return form;
}

export function createLiveDocumentVaultApi(ctx: ApiClientContext): DocumentVaultApi {
  return {
    isMock: false,
    canOpenOriginal: false,
    async listDocuments(patientId) {
      const body = await apiRequest<PaginatedResponse<DocumentDTO> | DocumentDTO[]>(
        `${patientPath(patientId, "documents")}?limit=${PAGE_LIMIT}`,
        { method: "GET" },
        ctx,
      );
      return itemsOf(body);
    },
    uploadDocument(patientId, input) {
      return apiRequest<DocumentUploadAcceptedDTO>(
        patientPath(patientId, "documents"),
        { method: "POST", body: uploadFormData(input) },
        ctx,
      );
    },
    async listExtractions(documentId) {
      const body = await apiRequest<PaginatedResponse<ExtractedFactDTO> | ExtractedFactDTO[]>(
        `/documents/${encodeURIComponent(documentId)}/extractions?limit=${PAGE_LIMIT}`,
        { method: "GET" },
        ctx,
      );
      return itemsOf(body);
    },
    reviewFact(factId, body) {
      return apiRequest<ExtractedFactDTO>(
        `/extractions/${encodeURIComponent(factId)}/review`,
        { method: "POST", body: JSON.stringify(body) },
        ctx,
      );
    },
    async openOriginal() {
      throw new WaselCareApiError(
        0,
        "CLIENT_PREVIEW_UNAVAILABLE",
        "Viewing the original file is not available yet (integration pending).",
      );
    },
  };
}
