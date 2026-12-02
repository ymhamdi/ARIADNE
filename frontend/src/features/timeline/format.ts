import type { DataCategory } from "@/lib/types/contracts";
import type { KnownTimelineEventType } from "@/features/timeline/types";

const TZ = "Africa/Tunis";

/** Stable grouping key: the calendar day in Tunisia time (`YYYY-MM-DD`). */
const DAY_KEY = new Intl.DateTimeFormat("en-CA", {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  timeZone: TZ,
});
const DAY_HEADING = new Intl.DateTimeFormat("en-GB", {
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: TZ,
});
const TIME = new Intl.DateTimeFormat("en-GB", { timeStyle: "short", timeZone: TZ });

function parse(iso: string): Date | null {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function dayKey(iso: string): string {
  const d = parse(iso);
  return d ? DAY_KEY.format(d) : "unknown";
}

export function formatDayHeading(iso: string): string {
  const d = parse(iso);
  return d ? DAY_HEADING.format(d) : "Unknown date";
}

export function formatTime(iso: string): string {
  const d = parse(iso);
  return d ? TIME.format(d) : "";
}

export const EVENT_TYPE_LABELS: Record<KnownTimelineEventType, string> = {
  DocumentUploaded: "Document",
  FactConfirmed: "Confirmed information",
  EncounterSigned: "Consultation",
  PrescriptionIssued: "Prescription",
  MedicationDispensed: "Medication dispensed",
  CareTaskCreated: "Care task",
  ConditionCaseActivated: "Condition follow-up",
  ConditionMeasurementRecorded: "Measurement",
  AIOutputReviewed: "Reviewed AI output",
};

/** Unknown event types are shown as readable words rather than hidden. */
export function eventTypeLabel(eventType: string): string {
  if (eventType in EVENT_TYPE_LABELS) {
    return EVENT_TYPE_LABELS[eventType as KnownTimelineEventType];
  }
  return eventType.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/_/g, " ");
}

const SOURCE_MODULE_LABELS: Record<string, string> = {
  documents: "Document vault",
  patient_core: "Health record",
  medication: "Medications",
  coordination: "Care coordination",
  condition_registry: "Condition follow-up",
  cancer: "Cancer follow-up",
  diabetes: "Diabetes follow-up",
  ai: "AI assistant (reviewed by a person)",
};

export function sourceModuleLabel(module: string): string {
  return SOURCE_MODULE_LABELS[module] ?? module.replace(/_/g, " ");
}

export const CATEGORY_LABELS: Record<DataCategory, string> = {
  profile: "Profile",
  allergies: "Allergies",
  general_conditions: "Health conditions",
  observations: "Measurements",
  documents: "Documents",
  medications: "Medications",
  prescriptions: "Prescriptions",
  encounters: "Consultations",
  care_tasks: "Care tasks",
  appointments: "Appointments",
  cancer: "Cancer",
  diabetes: "Diabetes",
};

const WEEKDAY = new Intl.DateTimeFormat("en-GB", { weekday: "short", timeZone: TZ });
const DAY_NUMBER = new Intl.DateTimeFormat("en-GB", { day: "numeric", timeZone: TZ });
const MONTH_YEAR = new Intl.DateTimeFormat("en-GB", { month: "short", year: "numeric", timeZone: TZ });

export interface DayParts {
  /** "Today", "Yesterday" or a short weekday. */
  label: string;
  day: string;
  monthYear: string;
}

/** Pieces of the timeline's date column, relative to `now` in Tunisia time. */
export function dayParts(iso: string, now: Date = new Date()): DayParts | null {
  const d = parse(iso);
  if (!d) return null;
  const key = DAY_KEY.format(d);
  const yesterday = new Date(now.getTime() - 24 * 60 * 60 * 1000);
  const label =
    key === DAY_KEY.format(now) ? "Today" : key === DAY_KEY.format(yesterday) ? "Yesterday" : WEEKDAY.format(d);
  return { label, day: DAY_NUMBER.format(d), monthYear: MONTH_YEAR.format(d) };
}
