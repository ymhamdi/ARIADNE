import type {
  CareTaskStatus,
  CareTaskType,
  TaskSourceModule,
} from "@/features/care-coordination/types";

/** Clinical times are shown in Tunisia time so every viewer sees the same wall clock. */
const DATE_TIME = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Africa/Tunis",
});

const DATE = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "Africa/Tunis" });

/** Due dates are shown without a time. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "No date";
  const parsed = new Date(iso);
  return Number.isNaN(parsed.getTime()) ? "Invalid date" : DATE.format(parsed);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "No date";
  const parsed = new Date(iso);
  return Number.isNaN(parsed.getTime()) ? "Invalid date" : DATE_TIME.format(parsed);
}

export const TASK_TYPE_LABELS: Record<CareTaskType, string> = {
  follow_up_visit: "Follow-up visit",
  lab_test: "Lab test",
  imaging: "Imaging",
  medication_review: "Medication review",
  referral_follow_up: "Specialist visit",
  patient_education: "Patient education",
  other: "Other",
};

export const TASK_STATUS_LABELS: Record<CareTaskStatus, string> = {
  pending: "To do",
  in_progress: "In progress",
  completed: "Done",
  cancelled: "Cancelled",
  // Never "missed" or "late": we only know nobody recorded an outcome.
  status_unknown: "Status unknown",
};

export const SOURCE_LABELS: Record<TaskSourceModule, string | null> = {
  manual: null,
  cancer: "From oncology follow-up",
  diabetes: "From diabetes follow-up",
  document_fact: "From a confirmed document",
};
