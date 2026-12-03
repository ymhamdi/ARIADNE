import type {
  DocumentType,
  FactValue,
  ProcessingJobStatus,
} from "@/features/document-vault/types";

export const DOCUMENT_TYPE_LABELS: Record<DocumentType, string> = {
  discharge_summary: "Discharge summary",
  lab_report: "Lab report",
  imaging_report: "Imaging report",
  prescription: "Prescription",
  referral_letter: "Referral letter",
  pathology_report: "Pathology report",
  other: "Other document",
};

export const DOCUMENT_TYPES = Object.keys(DOCUMENT_TYPE_LABELS) as DocumentType[];

export const JOB_STATUS_META: Record<
  ProcessingJobStatus,
  { label: string; tone: "neutral" | "info" | "success" | "warning" | "danger" }
> = {
  queued: { label: "Waiting to be read", tone: "neutral" },
  processing: { label: "Being read…", tone: "info" },
  completed: { label: "Read — ready to review", tone: "success" },
  failed: { label: "Could not be read", tone: "danger" },
  needs_manual_review: { label: "Needs manual review", tone: "warning" },
};

export function isProcessing(status: ProcessingJobStatus): boolean {
  return status === "queued" || status === "processing";
}

const FACT_CATEGORY_LABELS: Record<string, string> = {
  allergy: "Allergy",
  allergies: "Allergy",
  medication: "Medication",
  medications: "Medication",
  condition: "Health condition",
  general_conditions: "Health condition",
  observation: "Measurement",
  observations: "Measurement",
  follow_up: "Follow-up instruction",
  care_tasks: "Follow-up instruction",
};

export function factCategoryLabel(category: string): string {
  return FACT_CATEGORY_LABELS[category] ?? humanize(category);
}

export function humanize(key: string): string {
  const words = key.replace(/[_.[\]]+/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function formatFactValue(value: FactValue): string {
  if (value === null) return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Limits from docs/contracts/error-handling.md (`413 DOCUMENT_TOO_LARGE`, `415 UNSUPPORTED_MEDIA_TYPE`). */
export const MAX_UPLOAD_BYTES = 20 * 1024 * 1024;
export const ACCEPTED_MIME_TYPES = ["application/pdf", "image/png", "image/jpeg"] as const;

/** Client-side check for fast feedback only; the server validates again. */
export function validateUploadFile(file: File | null): string | null {
  if (!file) return "Choose a file to upload.";
  if (!(ACCEPTED_MIME_TYPES as readonly string[]).includes(file.type)) {
    return "Only PDF, PNG or JPEG files can be uploaded.";
  }
  if (file.size > MAX_UPLOAD_BYTES) return "This file is larger than 20 MB.";
  if (file.size === 0) return "This file is empty.";
  return null;
}
