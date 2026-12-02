/**
 * Document Vault DTOs (Member 3).
 *
 * ⚠️ PROVISIONAL CONTRACT (integration blocker D5). Member 2's `backend/app/modules/documents/`
 * has no schemas or router yet. These shapes are assembled from the documented sources below and
 * MUST be re-checked against Member 2's `schemas.py` once it exists:
 *
 * - `docs/contracts/data-dictionary.md` §3 — `Document`, `ExtractedFact`, `FactReview` fields.
 * - `docs/contracts/shared-schemas.md` — `DocumentType`, `ProcessingJobStatus` enums.
 * - `docs/workflows/document-processing.md` — `202 Accepted (document_id, job_id)`,
 *   review `decision="confirmed"|"corrected"`.
 * - `docs/modules/patient-workspace/AGENT_GUIDE.md` §9 — list exposes `job_status` for polling.
 * - Member 6's `ExtractedFactCandidate` (`backend/app/ai/schemas.py`) — fact categories and the
 *   open `extracted_value` object.
 *
 * Fields marked "UNDOCUMENTED" are assumptions the backend has not confirmed.
 */
import type { SourceReferenceDTO, VerificationStatus } from "@/lib/types/contracts";

/** `DocumentType` from shared-schemas.md (not yet mirrored in `@/lib/types`). */
export type DocumentType =
  | "discharge_summary"
  | "lab_report"
  | "imaging_report"
  | "prescription"
  | "referral_letter"
  | "pathology_report"
  | "other";

/** `ProcessingJobStatus` from shared-schemas.md (not yet mirrored in `@/lib/types`). */
export type ProcessingJobStatus =
  | "queued"
  | "processing"
  | "completed"
  | "failed"
  | "needs_manual_review";

export interface DocumentDTO {
  id: string;
  patient_id: string;
  document_type: DocumentType;
  title: string;
  mime_type: string;
  byte_size: number;
  uploaded_by_user_id: string;
  uploaded_at: string;
  /** ISO date the document refers to, if known. */
  document_date: string | null;
  /** `Document.status` — values are not documented; displayed only via `job_status`. */
  status: string;
  /** Latest processing job status (patient-workspace guide §9). */
  job_status: ProcessingJobStatus;
}

/** `202 Accepted` body of `POST /patients/{id}/documents` (document-processing workflow). */
export interface DocumentUploadAcceptedDTO {
  document_id: string;
  job_id: string;
  /** UNDOCUMENTED field name; the guide's sequence diagram shows `status="queued"`. */
  status: ProcessingJobStatus;
}

/** UNDOCUMENTED multipart field names: mirror the `Document` columns. */
export interface DocumentUploadInput {
  file: File;
  document_type: DocumentType;
  title?: string;
  document_date?: string;
}

/** Categories emitted by Member 6's extractor. */
export type FactCategory = "allergy" | "medication" | "condition" | "observation" | "follow_up";

/** JSON values an extractor may emit. */
export type FactValue = string | number | boolean | null | FactValue[] | { [key: string]: FactValue };

export interface ExtractedFactDTO {
  id: string;
  document_id: string;
  job_id: string;
  fact_category: FactCategory | string;
  field_path: string;
  extracted_value_json: Record<string, FactValue>;
  confidence: number;
  /** Always starts as `ai_extracted`; becomes `patient_confirmed` / `rejected` after review. */
  review_status: VerificationStatus;
  /** api-contracts.md: extractions are listed "with SourceReference". Embedded shape assumed. */
  source_reference: SourceReferenceDTO | null;
}

/** "confirmed" / "corrected" are documented; "rejected" is UNDOCUMENTED (contract gap). */
export type FactReviewDecision = "confirmed" | "corrected" | "rejected";

/** Body of `POST /extractions/{fact_id}/review` (FactReview fields from the data dictionary). */
export interface FactReviewRequest {
  decision: FactReviewDecision;
  corrected_value_json?: Record<string, FactValue>;
  comment?: string;
}
