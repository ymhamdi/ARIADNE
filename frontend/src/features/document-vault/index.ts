/**
 * Public surface of the Document Vault feature (Member 3).
 * Route pages and other features import ONLY from this file.
 */
export { DocumentVault } from "@/features/document-vault/components/DocumentVault";
export type { DocumentVaultProps } from "@/features/document-vault/components/DocumentVault";
export { DocumentReview } from "@/features/document-vault/components/DocumentReview";
export type { DocumentReviewProps } from "@/features/document-vault/components/DocumentReview";
export { DocumentUploadForm } from "@/features/document-vault/components/DocumentUploadForm";
export { DocumentList } from "@/features/document-vault/components/DocumentList";
export { FactReviewCard } from "@/features/document-vault/components/FactReviewCard";
export { FactCorrectionForm } from "@/features/document-vault/components/FactCorrectionForm";
export { OriginalFileViewer } from "@/features/document-vault/components/OriginalFileViewer";
export { ProcessingStatusBadge } from "@/features/document-vault/components/ProcessingStatusBadge";
export {
  createLiveDocumentVaultApi,
  itemsOf,
  uploadFormData,
  type DocumentVaultApi,
} from "@/features/document-vault/api";
export {
  buildSyntheticDocuments,
  buildSyntheticFacts,
  createMockDocumentVaultApi,
  SYNTHETIC_DOCUMENT_IDS,
} from "@/features/document-vault/mocks";
export {
  DEFAULT_POLL_INTERVAL_MS,
  useDocumentReview,
  useDocuments,
  useDocumentVaultApi,
} from "@/features/document-vault/hooks";
export {
  ACCEPTED_MIME_TYPES,
  DOCUMENT_TYPE_LABELS,
  isProcessing,
  MAX_UPLOAD_BYTES,
  validateUploadFile,
} from "@/features/document-vault/format";
export { describeDocumentError } from "@/features/document-vault/errors";
export type * from "@/features/document-vault/types";
