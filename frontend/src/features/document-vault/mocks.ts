/**
 * MOCK_ADAPTER — synthetic Document Vault for local development and tests.
 *
 * NOT a real integration (AGENTS.md rule 13). Every document and fact is fictional. Behaviour
 * follows the documented workflow (docs/workflows/document-processing.md):
 * - upload validates PDF/PNG/JPEG ≤ 20 MB (413 / 415) and returns `202`-style `{document_id, job_id}`;
 * - each `listDocuments` call advances pending jobs `queued → processing → completed`, so polling
 *   can be exercised deterministically without timers;
 * - completed jobs produce `ai_extracted` candidate facts with a page/span source reference;
 * - reviews are non-destructive and only allowed on `ai_extracted` facts.
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import type { DocumentVaultApi } from "@/features/document-vault/api";
import { ACCEPTED_MIME_TYPES, MAX_UPLOAD_BYTES } from "@/features/document-vault/format";
import type {
  DocumentDTO,
  ExtractedFactDTO,
  FactValue,
  ProcessingJobStatus,
} from "@/features/document-vault/types";

export const MOCK_ADAPTER = true;

const DAY_MS = 24 * 60 * 60 * 1000;
const NEXT_STATUS: Partial<Record<ProcessingJobStatus, ProcessingJobStatus>> = {
  queued: "processing",
  processing: "completed",
};

export const SYNTHETIC_DOCUMENT_IDS = {
  dischargeSummary: SYNTHETIC_PATIENT_IDS.documentId,
  labReport: "00000000-0000-4000-8000-00000000d0c2",
  blurryPhoto: "00000000-0000-4000-8000-00000000d0c3",
} as const;

function doc(
  id: string,
  title: string,
  document_type: DocumentDTO["document_type"],
  job_status: ProcessingJobStatus,
  uploadedAt: string,
  mime_type = "application/pdf",
): DocumentDTO {
  return {
    id,
    patient_id: SYNTHETIC_PATIENT_IDS.patientId,
    document_type,
    title,
    mime_type,
    byte_size: 184_320,
    uploaded_by_user_id: SYNTHETIC_PATIENT_IDS.userId,
    uploaded_at: uploadedAt,
    document_date: uploadedAt.slice(0, 10),
    status: "stored",
    job_status,
  };
}

function fact(
  id: string,
  documentId: string,
  fact_category: string,
  field_path: string,
  extracted_value_json: Record<string, FactValue>,
  confidence: number,
  page_number: number,
  text_span: string,
  section: string | null = null,
): ExtractedFactDTO {
  return {
    id,
    document_id: documentId,
    job_id: `${documentId.slice(0, -4)}j0b1`,
    fact_category,
    field_path,
    extracted_value_json,
    confidence,
    review_status: "ai_extracted",
    source_reference: { document_id: documentId, page_number, section, text_span },
  };
}

export function buildSyntheticDocuments(now: Date = new Date()): DocumentDTO[] {
  const ago = (days: number) => new Date(now.getTime() - days * DAY_MS).toISOString();
  return [
    doc(SYNTHETIC_DOCUMENT_IDS.dischargeSummary, "Discharge summary (synthetic)", "discharge_summary", "completed", ago(3)),
    doc(SYNTHETIC_DOCUMENT_IDS.labReport, "Blood test results (synthetic)", "lab_report", "completed", ago(30)),
    doc(SYNTHETIC_DOCUMENT_IDS.blurryPhoto, "Photo of a letter (synthetic)", "other", "needs_manual_review", ago(40), "image/jpeg"),
  ];
}

export function buildSyntheticFacts(): ExtractedFactDTO[] {
  const d = SYNTHETIC_DOCUMENT_IDS.dischargeSummary;
  return [
    fact("00000000-0000-4000-8000-00000000f001", d, "allergy", "allergies[].substance", { substance: "Sulfonamides" }, 0.91, 2, "Allergy: sulfonamides (rash)", "Allergies"),
    fact("00000000-0000-4000-8000-00000000f002", d, "medication", "medications[]", { drug_name: "Metformin", dose_text: "850 mg", frequency: "twice daily" }, 0.88, 2, "Metformin 850mg twice daily", "Discharge medications"),
    fact("00000000-0000-4000-8000-00000000f003", d, "condition", "conditions[].label", { label: "Iron-deficiency anaemia" }, 0.74, 1, "Iron-deficiency anaemia noted", "Diagnoses"),
    fact("00000000-0000-4000-8000-00000000f004", d, "follow_up", "follow_ups[].instruction", { instruction: "Repeat blood test in 4 weeks" }, 0.67, 3, "Repeat blood test in 4 weeks", "Follow-up"),
    fact("00000000-0000-4000-8000-00000000f005", SYNTHETIC_DOCUMENT_IDS.labReport, "observation", "observations[].hba1c_percent", { label: "HbA1c", value_numeric: 7.2, unit: "%" }, 0.95, 1, "HbA1c 7.2 %"),
  ];
}

/** Synthetic "page text" served for the original-file preview; never a real document. */
function syntheticFileText(document: DocumentDTO, facts: ExtractedFactDTO[]): string {
  const lines = [
    "SYNTHETIC DOCUMENT — Données fictives — not a real medical record",
    `Title: ${document.title}`,
    "",
    ...facts.map((f) => `[page ${f.source_reference?.page_number ?? "?"}] ${f.source_reference?.text_span ?? ""}`),
  ];
  return lines.join("\n");
}

export interface MockDocumentVaultOptions {
  documents?: DocumentDTO[];
  facts?: ExtractedFactDTO[];
  patientId?: string;
  now?: () => Date;
}

export function createMockDocumentVaultApi(options: MockDocumentVaultOptions = {}): DocumentVaultApi {
  const now = options.now ?? (() => new Date());
  const patientId = options.patientId ?? SYNTHETIC_PATIENT_IDS.patientId;
  const documents: DocumentDTO[] = options.documents ?? buildSyntheticDocuments(now());
  const facts: ExtractedFactDTO[] = options.facts ?? buildSyntheticFacts();
  let counter = 0;

  const nextId = (prefix: string) => {
    counter += 1;
    return `00000000-0000-4000-${prefix}-${counter.toString(16).padStart(12, "0")}`;
  };
  const copy = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T;
  const forbidden = () =>
    new WaselCareApiError(403, "ACCESS_DENIED_RELATIONSHIP", "MOCK_ADAPTER: no relationship with this patient.");
  const findDocument = (id: string) => {
    const found = documents.find((d) => d.id === id);
    if (!found) throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "MOCK_ADAPTER: document not found.");
    return found;
  };

  function completeJob(document: DocumentDTO) {
    facts.push(
      fact(nextId("f000"), document.id, "follow_up", "follow_ups[].instruction", { instruction: "Book a follow-up visit" }, 0.7, 1, "Please book a follow-up visit", "Plan"),
    );
  }

  return {
    isMock: true,
    canOpenOriginal: true,

    async listDocuments(requestedId) {
      if (requestedId !== patientId) throw forbidden();
      for (const d of documents) {
        const next = NEXT_STATUS[d.job_status];
        if (next) {
          d.job_status = next;
          if (next === "completed") completeJob(d);
        }
      }
      return copy([...documents].sort((a, b) => b.uploaded_at.localeCompare(a.uploaded_at)));
    },

    async uploadDocument(requestedId, input) {
      if (requestedId !== patientId) throw forbidden();
      if (!(ACCEPTED_MIME_TYPES as readonly string[]).includes(input.file.type)) {
        throw new WaselCareApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Only PDF, PNG or JPEG files are accepted.");
      }
      if (input.file.size > MAX_UPLOAD_BYTES) {
        throw new WaselCareApiError(413, "DOCUMENT_TOO_LARGE", "The file exceeds 20 MB.");
      }
      const created: DocumentDTO = {
        ...doc(nextId("d000"), input.title?.trim() || input.file.name, input.document_type, "queued", now().toISOString(), input.file.type),
        byte_size: input.file.size,
        document_date: input.document_date ?? null,
      };
      documents.push(created);
      return { document_id: created.id, job_id: nextId("e000"), status: "queued" };
    },

    async listExtractions(documentId) {
      findDocument(documentId);
      return copy(facts.filter((f) => f.document_id === documentId));
    },

    async reviewFact(factId, body) {
      const target = facts.find((f) => f.id === factId);
      if (!target) throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "MOCK_ADAPTER: fact not found.");
      if (target.review_status !== "ai_extracted") {
        throw new WaselCareApiError(400, "INVALID_STATE_TRANSITION", "This fact has already been reviewed.");
      }
      if (body.decision === "corrected" && !body.corrected_value_json) {
        throw new WaselCareApiError(422, "SCHEMA_CONSTRAINT_FAILED", "A corrected value is required.");
      }
      // Non-destructive: the original extraction is kept; only the review status changes.
      target.review_status = body.decision === "rejected" ? "rejected" : "patient_confirmed";
      return copy(target);
    },

    async openOriginal(documentId) {
      const document = findDocument(documentId);
      const text = syntheticFileText(document, facts.filter((f) => f.document_id === documentId));
      return new Blob([text], { type: "text/plain" });
    },
  };
}
