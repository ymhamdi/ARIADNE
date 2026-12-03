import type {
  AppointmentDTO,
  AppointmentStatus,
  CareTaskDTO,
  CareTaskStatus,
  CareTaskType,
  TaskSourceModule,
} from "@/features/patient-dashboard/care/types";

const TZ = "Africa/Tunis";
const DAY_KEY = new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", timeZone: TZ });
const SHORT_DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: TZ });
const LONG_DATE = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: TZ });
const WEEKDAY = new Intl.DateTimeFormat("en-GB", { weekday: "short", timeZone: TZ });
const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", timeZone: TZ });
const MONTH = new Intl.DateTimeFormat("en-GB", { month: "short", timeZone: TZ });
const TIME = new Intl.DateTimeFormat("en-GB", { timeStyle: "short", timeZone: TZ });

/** Patient wording. There is deliberately no "missed" or "overdue" label (AGENTS.md rule 4). */
export const TASK_STATUS_LABELS: Record<CareTaskStatus, string> = {
  pending: "To do",
  in_progress: "In progress",
  completed: "Done",
  status_unknown: "Not confirmed yet",
  cancelled: "Cancelled",
};

export const TASK_TYPE_LABELS: Record<CareTaskType, string> = {
  follow_up_visit: "Follow-up visit",
  lab_test: "Lab test",
  imaging: "Imaging",
  medication_review: "Medication review",
  referral_follow_up: "Referral",
  patient_education: "Preparation",
  other: "Task",
};

export const APPOINTMENT_STATUS_LABELS: Record<AppointmentStatus, string> = {
  scheduled: "Scheduled",
  confirmed: "Confirmed",
  completed: "Completed",
  cancelled: "Cancelled",
};

export function sourceTag(module: TaskSourceModule): { label: string; tone: "cancer" | "diabetes" } | null {
  if (module === "cancer") return { label: "Cancer follow-up", tone: "cancer" };
  if (module === "diabetes") return { label: "Diabetes follow-up", tone: "diabetes" };
  return null;
}

function parse(value: string | null): Date | null {
  if (!value) return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** Whole calendar days from `now` to `date`, counted in Tunisia time. */
export function daysUntil(date: Date, now: Date): number {
  const a = Date.parse(DAY_KEY.format(date));
  const b = Date.parse(DAY_KEY.format(now));
  return Math.round((a - b) / (24 * 60 * 60 * 1000));
}

/** "Due today", "Due tomorrow", "Due in 5 days", "Was due 3 Dec". Never "overdue". */
export function dueLabel(task: Pick<CareTaskDTO, "due_at">, now: Date = new Date()): string | null {
  const due = parse(task.due_at);
  if (!due) return null;
  const days = daysUntil(due, now);
  if (days === 0) return "Due today";
  if (days === 1) return "Due tomorrow";
  if (days > 1 && days <= 14) return `Due in ${days} days`;
  if (days > 14) return `Due ${SHORT_DATE.format(due)}`;
  return `Was due ${SHORT_DATE.format(due)}`;
}

export function formatShortDate(value: string | null): string {
  const d = parse(value);
  return d ? SHORT_DATE.format(d) : "";
}

export interface AppointmentWhen {
  weekday: string;
  day: string;
  month: string;
  long: string;
  time: string;
  relative: string | null;
}

export function appointmentWhen(appointment: Pick<AppointmentDTO, "start_at">, now: Date = new Date()): AppointmentWhen | null {
  const d = parse(appointment.start_at);
  if (!d) return null;
  const days = daysUntil(d, now);
  const relative = days === 0 ? "Today" : days === 1 ? "Tomorrow" : days > 1 && days <= 7 ? `In ${days} days` : null;
  return {
    weekday: WEEKDAY.format(d),
    day: DAY.format(d),
    month: MONTH.format(d),
    long: LONG_DATE.format(d),
    time: TIME.format(d),
    relative,
  };
}

/** Open tasks first: unconfirmed ones, then by due date (no date last). */
export function sortOpenTasks(tasks: CareTaskDTO[]): CareTaskDTO[] {
  const rank = (t: CareTaskDTO) => (t.status === "status_unknown" ? 0 : 1);
  return [...tasks].sort((a, b) => {
    if (rank(a) !== rank(b)) return rank(a) - rank(b);
    if (!a.due_at) return 1;
    if (!b.due_at) return -1;
    return a.due_at.localeCompare(b.due_at);
  });
}

export function isOpenTask(task: CareTaskDTO): boolean {
  return task.status === "pending" || task.status === "in_progress" || task.status === "status_unknown";
}
