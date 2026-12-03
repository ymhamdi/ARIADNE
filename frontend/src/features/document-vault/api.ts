/**
 * Document Vault API adapter (Member 3) — calls Member 2's endpoints from api-contracts.md
 * through Member 1's `apiRequest`. Request/response shapes are PROVISIONAL (see `types.ts`).
 */
import { apiBlobRequest, apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse, SourceReferenceDTO } from "@/lib/types/contracts";
import { patientPath } from "@/features/patient-dashboard";
import type {
  DocumentDTO,
  DocumentUploadAcceptedDTO,
  DocumentUploadInput,
  ExtractedFactDTO,
  FactReviewRequest,
  ProcessingJobStatus,
} from "@/features/document-vault/types";

export interface DocumentVaultApi {
  /** True for the synthetic MOCK_ADAPTER — screens label mock data as such. */
  readonly isMock: boolean;
  /** Whether the original file can be fetched for viewing via authenticated blob download. */
  readonly canOpenOriginal: boolean;
  listDocuments(patientId: string): Promise<DocumentDTO[]>;
  uploadDocument(patientId: string, input: DocumentUploadInput): Promise<DocumentUploadAcceptedDTO>;
  listExtractions(documentId: string): Promise<ExtractedFactDTO[]>;
  reviewFact(factId: string, body: FactReviewRequest): Promise<ExtractedFactDTO>;
  openOriginal(documentId: string): Promise<Blob>;
}

const PAGE_LIMIT = 100;

interface RawBackendDocument extends Omit<DocumentDTO, "job_status"> {
  job_status?: ProcessingJobStatus;
  latest_job?: { status: ProcessingJobStatus } | null;
}

interface RawBackendSourceRef extends SourceReferenceDTO {
  section_label?: string | null;
}

interface RawBackendFact extends Omit<ExtractedFactDTO, "source_reference" | "confidence"> {
  confidence: number | null;
  source_reference: RawBackendSourceRef | null;
}

function normalizeDocument(raw: RawBackendDocument): DocumentDTO {
  return {
    ...raw,
    job_status: raw.job_status ?? raw.latest_job?.status ?? "queued",
  };
}

function normalizeFact(raw: RawBackendFact): ExtractedFactDTO {
  const ref = raw.source_reference;
  return {
    ...raw,
    confidence: raw.confidence ?? 0,
    source_reference: ref
      ? {
          document_id: ref.document_id,
          page_number: ref.page_number ?? null,
          section: ref.section ?? ref.section_label ?? null,
          text_span: ref.text_span ?? null,
        }
      : null,
  };
}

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
    canOpenOriginal: true,
    async listDocuments(patientId) {
      const body = await apiRequest<PaginatedResponse<RawBackendDocument> | RawBackendDocument[]>(
        `${patientPath(patientId, "documents")}?limit=${PAGE_LIMIT}`,
        { method: "GET" },
        ctx,
      );
      return itemsOf(body).map(normalizeDocument);
    },
    uploadDocument(patientId, input) {
      return apiRequest<DocumentUploadAcceptedDTO>(
        patientPath(patientId, "documents"),
        { method: "POST", body: uploadFormData(input) },
        ctx,
      );
    },
    async listExtractions(documentId) {
      const body = await apiRequest<PaginatedResponse<RawBackendFact> | RawBackendFact[]>(
        `/documents/${encodeURIComponent(documentId)}/extractions?limit=${PAGE_LIMIT}`,
        { method: "GET" },
        ctx,
      );
      return itemsOf(body).map(normalizeFact);
    },
    async reviewFact(factId, body) {
      const updated = await apiRequest<RawBackendFact>(
        `/extractions/${encodeURIComponent(factId)}/review`,
        { method: "POST", body: JSON.stringify(body) },
        ctx,
      );
      return normalizeFact(updated);
    },
    openOriginal(documentId) {
      return apiBlobRequest(
        `/documents/${encodeURIComponent(documentId)}/download`,
        { method: "GET" },
        ctx,
      );
    },
  };
}
