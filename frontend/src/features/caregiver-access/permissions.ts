/**
 * What a patient can share with a caregiver, and the action strings sent to the server.
 *
 * OPEN QUESTION A2: the docs use `view_appointments` + `manage_reminders`
 * (consent-and-permissions.md, ADR-003), while Member 4's implemented coordination service checks
 * `view_appointments`, `view_care_tasks` and `manage_care_tasks`. Until the team picks one list,
 * this file uses the names the implemented backend enforces. Change them here only.
 *
 * There is deliberately no "full access" option (caregiver-access AGENT_GUIDE §12).
 */
import type { DataCategory } from "@/lib/types/contracts";

export const CAREGIVER_ACTIONS = {
  viewAppointments: "view_appointments",
  viewCareTasks: "view_care_tasks",
  manageCareTasks: "manage_care_tasks",
} as const;

export type CaregiverPermissionId = "appointments" | "care_tasks_view" | "care_tasks_manage";

export interface CaregiverPermissionOption {
  id: CaregiverPermissionId;
  label: string;
  description: string;
  actions: string[];
  categories: DataCategory[];
}

export const CAREGIVER_PERMISSION_OPTIONS: readonly CaregiverPermissionOption[] = [
  {
    id: "appointments",
    label: "See your upcoming appointments",
    description: "Date, time and place. Not the reason for a consultation note.",
    actions: [CAREGIVER_ACTIONS.viewAppointments],
    categories: ["appointments"],
  },
  {
    id: "care_tasks_view",
    label: "See your care tasks",
    description: "Tests and visits your care team planned, and whether they are done.",
    actions: [CAREGIVER_ACTIONS.viewCareTasks],
    categories: ["care_tasks"],
  },
  {
    id: "care_tasks_manage",
    label: "Mark care tasks as started or done for you",
    description: "Includes seeing your care tasks. They cannot create, change or cancel a task.",
    actions: [CAREGIVER_ACTIONS.viewCareTasks, CAREGIVER_ACTIONS.manageCareTasks],
    categories: ["care_tasks"],
  },
];

/** Union of the selected options, without duplicates, in a stable order. */
export function buildScope(selected: readonly CaregiverPermissionId[]): {
  actions: string[];
  categories: DataCategory[];
} {
  const actions = new Set<string>();
  const categories = new Set<DataCategory>();
  for (const option of CAREGIVER_PERMISSION_OPTIONS) {
    if (!selected.includes(option.id)) continue;
    option.actions.forEach((a) => actions.add(a));
    option.categories.forEach((c) => categories.add(c));
  }
  return { actions: [...actions].sort(), categories: [...categories].sort() };
}

const ACTION_LABELS: Record<string, string> = {
  [CAREGIVER_ACTIONS.viewAppointments]: "See appointments",
  [CAREGIVER_ACTIONS.viewCareTasks]: "See care tasks",
  [CAREGIVER_ACTIONS.manageCareTasks]: "Mark care tasks as started or done",
};

/** Plain-language list of what a grant allows. Unknown action names are shown, never hidden. */
export function describeActions(actions: readonly string[]): string[] {
  return actions.map((a) => ACTION_LABELS[a] ?? `Other permission: ${a.replace(/[._]/g, " ")}`);
}

export interface CaregiverAbilities {
  appointments: boolean;
  viewTasks: boolean;
  manageTasks: boolean;
}

/** What the caregiver view may render. A section needs both the action and the data category. */
export function abilitiesOf(actions: readonly string[], categories: readonly DataCategory[]): CaregiverAbilities {
  const has = (a: string) => actions.includes(a);
  const tasksCategory = categories.includes("care_tasks");
  const manageTasks = tasksCategory && has(CAREGIVER_ACTIONS.manageCareTasks);
  return {
    appointments: categories.includes("appointments") && has(CAREGIVER_ACTIONS.viewAppointments),
    viewTasks: tasksCategory && (has(CAREGIVER_ACTIONS.viewCareTasks) || manageTasks),
    manageTasks,
  };
}
