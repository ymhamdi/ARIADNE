/**
 * MOCK_ADAPTER — synthetic oncology data for local development and tests.
 *
 * NOT a real integration (AGENTS.md rule 13). Every value below is fabricated for demo purposes
 * and must never be replaced with real patient data (AGENTS.md rule 5).
 */
import type { CancerApi } from "@/features/cancer/api";
import type {
  CancerCaseSnapshot,
  CancerSymptomReportCreate,
  CancerSymptomReportDTO,
  ChemoCycleDTO,
  ChemoCycleStatus,
  TreatmentSessionDTO,
  TreatmentSessionStatus,
} from "@/features/cancer/types";
import type { ActorRole } from "@/lib/types/contracts";

export const MOCK_ADAPTER = true;

export const SYNTHETIC_IDS = {
  caseId: "00000000-0000-4000-8000-0000000ca5e1",
  patientId: "00000000-0000-4000-8000-0000000000a1",
  oncologistId: "00000000-0000-4000-8000-0000000000d1",
  clinicId: "00000000-0000-4000-8000-0000000000c1",
  planId: "00000000-0000-4000-8000-0000000000e1",
} as const;

const DAY_MS = 24 * 60 * 60 * 1000;

function shift(now: Date, days: number): Date {
  return new Date(now.getTime() + days * DAY_MS);
}
function iso(now: Date, days: number): string {
  return shift(now, days).toISOString();
}
function isoDate(now: Date, days: number): string {
  return iso(now, days).slice(0, 10);
}

/** Builds a synthetic snapshot with dates relative to `now` so the demo never goes stale. */
export function buildSyntheticSnapshot(
  caseId: string = SYNTHETIC_IDS.caseId,
  now: Date = new Date(),
): CancerCaseSnapshot {
  const { patientId, oncologistId, clinicId, planId } = SYNTHETIC_IDS;
  const created = iso(now, -60);
  const cycle = (n: number, status: ChemoCycleStatus, days: number): ChemoCycleDTO => ({
    id: `00000000-0000-4000-8000-00000000c${String(n).padStart(3, "0")}`,
    treatment_plan_id: planId,
    cycle_number: n,
    planned_start_date: isoDate(now, days),
    status,
  });
  const cycles = [
    cycle(1, "completed", -28),
    cycle(2, "in_progress", -7),
    cycle(3, "planned", 14),
    cycle(4, "planned", 35),
  ];
  const session = (
    id: string,
    cycleIdx: number,
    status: TreatmentSessionStatus,
    scheduledDays: number,
    actualDays: number | null,
  ): TreatmentSessionDTO => ({
    id,
    cycle_id: cycles[cycleIdx].id,
    condition_case_id: caseId,
    patient_id: patientId,
    facility_org_id: clinicId,
    scheduled_at: iso(now, scheduledDays),
    actual_at: actualDays === null ? null : iso(now, actualDays),
    status,
    clinician_note_ref: null,
    recorded_by_user_id: oncologistId,
    verification_status: "clinician_verified",
    created_at: created,
    updated_at: created,
  });

  return {
    profile: {
      condition_case_id: caseId,
      patient_id: patientId,
      diagnosis_label: "Synthetic breast carcinoma (demo)",
      diagnosis_date: isoDate(now, -75),
      stage_summary: "Stage II (synthetic)",
      oncology_team_summary: "Synthetic Oncology Clinic — Dr. Demo Oncologist",
      verification_status: "clinician_verified",
      recorded_by_user_id: oncologistId,
      recorded_by_role: "clinician",
      created_at: created,
      updated_at: created,
    },
    plans: [
      {
        id: planId,
        condition_case_id: caseId,
        patient_id: patientId,
        regimen_name: "Synthetic regimen A (demo)",
        protocol_ref: "SYN-PROTOCOL-001",
        planned_cycles: 4,
        start_date: isoDate(now, -28),
        status: "active",
        approved_by_clinician_id: oncologistId,
        organization_id: clinicId,
        verification_status: "clinician_verified",
        cycles,
        created_at: created,
        updated_at: created,
      },
    ],
    sessions: [
      session("00000000-0000-4000-8000-00000000f001", 0, "completed", -28, -28),
      session("00000000-0000-4000-8000-00000000f002", 1, "status_unknown", -2, null),
      session("00000000-0000-4000-8000-00000000f003", 1, "scheduled", 5, null),
      session("00000000-0000-4000-8000-00000000f004", 2, "scheduled", 14, null),
    ],
    symptoms: [
      {
        id: "00000000-0000-4000-8000-00000000b001",
        condition_case_id: caseId,
        patient_id: patientId,
        symptom_name: "Fatigue",
        severity_grade: 2,
        onset_at: iso(now, -3),
        patient_note: "Tired in the afternoons (synthetic).",
        verification_status: "self_reported",
        recorded_by_user_id: patientId,
        recorded_by_role: "patient",
        created_at: iso(now, -3),
      },
      {
        id: "00000000-0000-4000-8000-00000000b002",
        condition_case_id: caseId,
        patient_id: patientId,
        symptom_name: "Nausea",
        severity_grade: 1,
        onset_at: iso(now, -10),
        patient_note: null,
        verification_status: "clinician_verified",
        recorded_by_user_id: oncologistId,
        recorded_by_role: "clinician",
        created_at: iso(now, -10),
      },
    ],
    followUps: [
      {
        id: "00000000-0000-4000-8000-00000000a001",
        condition_case_id: caseId,
        patient_id: patientId,
        due_date: isoDate(now, 10),
        requested_tests: ["Complete blood count (synthetic)"],
        pending_result: true,
        owner_user_id: oncologistId,
        care_task_id: null,
        created_at: created,
        updated_at: created,
      },
      {
        id: "00000000-0000-4000-8000-00000000a002",
        condition_case_id: caseId,
        patient_id: patientId,
        due_date: isoDate(now, -5),
        requested_tests: ["Imaging review (synthetic)"],
        pending_result: true,
        owner_user_id: oncologistId,
        care_task_id: null,
        created_at: created,
        updated_at: created,
      },
      {
        id: "00000000-0000-4000-8000-00000000a003",
        condition_case_id: caseId,
        patient_id: patientId,
        due_date: isoDate(now, -30),
        requested_tests: ["Baseline review (synthetic)"],
        pending_result: false,
        owner_user_id: oncologistId,
        care_task_id: null,
        created_at: created,
        updated_at: created,
      },
    ],
  };
}

interface MockOptions {
  snapshot?: CancerCaseSnapshot;
  /** Emulates the server deriving provenance from the verified role. */
  reporterRole?: Extract<ActorRole, "patient" | "caregiver" | "clinician">;
}

/** MOCK_ADAPTER implementing `CancerApi` in memory. */
export function createMockCancerApi(options: MockOptions = {}): CancerApi {
  const reporterRole = options.reporterRole ?? "patient";
  let snapshot: CancerCaseSnapshot | null = options.snapshot ?? null;
  let counter = 0;

  const clone = <T,>(value: T): T => JSON.parse(JSON.stringify(value)) as T;

  return {
    isMock: true,
    async loadCase(caseId) {
      snapshot ??= buildSyntheticSnapshot(caseId);
      return clone(snapshot);
    },
    async createSymptom(caseId, body: CancerSymptomReportCreate) {
      if (!body.symptom_name.trim() || body.severity_grade < 1 || body.severity_grade > 5) {
        throw new Error("MOCK_ADAPTER: invalid symptom payload");
      }
      snapshot ??= buildSyntheticSnapshot(caseId);
      counter += 1;
      const now = new Date().toISOString();
      const report: CancerSymptomReportDTO = {
        id: `mock-symptom-${counter}`,
        condition_case_id: caseId,
        patient_id: SYNTHETIC_IDS.patientId,
        symptom_name: body.symptom_name,
        severity_grade: body.severity_grade,
        onset_at: body.onset_at ?? null,
        patient_note: body.patient_note ?? null,
        verification_status: reporterRole === "clinician" ? "clinician_verified" : "self_reported",
        recorded_by_user_id: `mock-${reporterRole}`,
        recorded_by_role: reporterRole,
        created_at: now,
      };
      snapshot.symptoms = [report, ...snapshot.symptoms];
      return clone(report);
    },
  };
}
