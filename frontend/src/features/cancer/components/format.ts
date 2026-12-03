import type {
  ChemoCycleStatus,
  OncologyFollowUpDTO,
  SeverityGrade,
  TreatmentPlanStatus,
  TreatmentSessionStatus,
} from "@/features/cancer/types";
import type { ActorRole } from "@/lib/types/contracts";

export type Tone = "neutral" | "info" | "success" | "warning" | "danger";

export interface StatusMeta {
  label: string;
  tone: Tone;
}

export const PLAN_STATUS: Record<TreatmentPlanStatus, StatusMeta> = {
  active: { label: "Active", tone: "info" },
  on_hold: { label: "On hold", tone: "warning" },
  completed: { label: "Completed", tone: "success" },
  discontinued: { label: "Discontinued", tone: "neutral" },
};

export const CYCLE_STATUS: Record<ChemoCycleStatus, StatusMeta> = {
  planned: { label: "Planned", tone: "neutral" },
  in_progress: { label: "In progress", tone: "info" },
  delayed: { label: "Delayed", tone: "warning" },
  completed: { label: "Completed", tone: "success" },
  cancelled: { label: "Cancelled", tone: "neutral" },
};

/** `status_unknown` is phrased as pending confirmation — never as a missed session. */
export const SESSION_STATUS: Record<TreatmentSessionStatus, StatusMeta> = {
  scheduled: { label: "Scheduled", tone: "info" },
  postponed: { label: "Postponed", tone: "warning" },
  completed: { label: "Completed", tone: "success" },
  cancelled: { label: "Cancelled", tone: "neutral" },
  status_unknown: { label: "Status unknown — pending confirmation", tone: "warning" },
};

/** Neutral scale wording; the panel never interprets a grade or escalates it. */
export const SEVERITY_LABEL: Record<SeverityGrade, string> = {
  1: "1 — mildest",
  2: "2",
  3: "3",
  4: "4",
  5: "5 — most severe",
};

export const REPORTER_LABEL: Partial<Record<ActorRole, string>> = {
  patient: "Reported by patient",
  caregiver: "Reported by caregiver",
  clinician: "Recorded by clinician",
};

export function todayIsoDate(now: Date = new Date()): string {
  return now.toISOString().slice(0, 10);
}

/**
 * Follow-up display state. A past-due follow-up whose result is still pending is surfaced as
 * "status unknown" (AGENTS.md rule 4) — it is never framed as overdue or non-compliant.
 */
export function followUpState(followUp: OncologyFollowUpDTO, today: string = todayIsoDate()): StatusMeta {
  if (!followUp.pending_result) {
    return { label: "Result received", tone: "success" };
  }
  if (followUp.due_date < today) {
    return { label: "Follow-up status unknown — pending confirmation", tone: "warning" };
  }
  return { label: "Result pending", tone: "info" };
}

const DATE_ONLY = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "UTC" });
const DATE_TIME = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

/** Formats `YYYY-MM-DD` as a calendar date (UTC, so it never shifts by a day). */
export function formatDate(value: string | null | undefined): string {
  if (!value) return "Not recorded";
  return DATE_ONLY.format(new Date(`${value.slice(0, 10)}T00:00:00Z`));
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "Not recorded";
  return DATE_TIME.format(new Date(value));
}
