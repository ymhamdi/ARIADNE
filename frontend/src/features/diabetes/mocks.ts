/**
 * MOCK_ADAPTER — synthetic diabetes data for local development and unit tests.
 *
 * NOT a real integration (AGENTS.md rule 13). Synthetic values only (AGENTS.md rule 5).
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import type { ActorRole } from "@/lib/types/contracts";
import type { DiabetesApi } from "@/features/diabetes/api";
import type {
  DiabetesCaseSnapshot,
  DiabetesProfileDTO,
  DiabetesProfileUpdate,
  DiabetesSymptomReportCreate,
  DiabetesSymptomReportDTO,
  GlucoseReadingCreate,
  GlucoseReadingDTO,
  GlucoseTrendStatsDTO,
  GlucoseUnit,
  HbA1cRecordCreate,
  HbA1cRecordDTO,
  TrendWindowDays,
} from "@/features/diabetes/types";

export const MOCK_ADAPTER = true;
const MG_DL_PER_MMOL_L = 18.0182;

export const SYNTHETIC_DIABETES_IDS = {
  caseId: "00000000-0000-4000-8000-0000000d1a01",
  patientId: "00000000-0000-4000-8000-0000000000a1",
  clinicianId: "00000000-0000-4000-8000-0000000000d2",
  documentId: "00000000-0000-4000-8000-00000000d0c1",
} as const;

const DAY_MS = 24 * 60 * 60 * 1000;

function round2(n: number): number {
  return Math.round(n * 100) / 100;
}

export function toMgDl(value: number, unit: GlucoseUnit): number {
  return unit === "mg/dL" ? round2(value) : round2(value * MG_DL_PER_MMOL_L);
}

export function toMmolL(valueMgDl: number): number {
  return round2(valueMgDl / MG_DL_PER_MMOL_L);
}

export function computeMockTrends(
  caseId: string,
  readings: GlucoseReadingDTO[],
  windowDays: TrendWindowDays,
  targetMin: number | null,
  targetMax: number | null,
  now: Date = new Date(),
): GlucoseTrendStatsDTO {
  const cutoff = now.getTime() - windowDays * DAY_MS;
  const inWindow = readings
    .filter((r) => {
      const ts = new Date(r.measured_at).getTime();
      return ts >= cutoff && ts <= now.getTime();
    })
    .sort((a, b) => new Date(b.measured_at).getTime() - new Date(a.measured_at).getTime());

  if (inWindow.length === 0) {
    return {
      condition_case_id: caseId,
      window_days: windowDays,
      as_of: now.toISOString(),
      reading_count: 0,
      min_mg_dl: null,
      max_mg_dl: null,
      avg_mg_dl: null,
      min_mmol_l: null,
      max_mmol_l: null,
      avg_mmol_l: null,
      target_min_mg_dl: targetMin,
      target_max_mg_dl: targetMax,
      in_range_count: 0,
      below_range_count: 0,
      above_range_count: 0,
      latest_reading: null,
    };
  }

  const values = inWindow.map((r) => r.value_mg_dl);
  const minMg = round2(Math.min(...values));
  const maxMg = round2(Math.max(...values));
  const avgMg = round2(values.reduce((acc, v) => acc + v, 0) / values.length);

  let inRange = 0;
  let belowRange = 0;
  let aboveRange = 0;
  if (targetMin !== null || targetMax !== null) {
    for (const v of values) {
      if (targetMin !== null && v < targetMin) belowRange += 1;
      else if (targetMax !== null && v > targetMax) aboveRange += 1;
      else inRange += 1;
    }
  }

  return {
    condition_case_id: caseId,
    window_days: windowDays,
    as_of: now.toISOString(),
    reading_count: inWindow.length,
    min_mg_dl: minMg,
    max_mg_dl: maxMg,
    avg_mg_dl: avgMg,
    min_mmol_l: toMmolL(minMg),
    max_mmol_l: toMmolL(maxMg),
    avg_mmol_l: toMmolL(avgMg),
    target_min_mg_dl: targetMin,
    target_max_mg_dl: targetMax,
    in_range_count: inRange,
    below_range_count: belowRange,
    above_range_count: aboveRange,
    latest_reading: inWindow[0],
  };
}

export function buildSyntheticDiabetesSnapshot(
  caseId: string = SYNTHETIC_DIABETES_IDS.caseId,
  now: Date = new Date(),
): DiabetesCaseSnapshot {
  const { patientId, clinicianId, documentId } = SYNTHETIC_DIABETES_IDS;
  const iso = (daysAgo: number) => new Date(now.getTime() - daysAgo * DAY_MS).toISOString();
  const isoDate = (daysDelta: number) =>
    new Date(now.getTime() + daysDelta * DAY_MS).toISOString().slice(0, 10);

  const readings: GlucoseReadingDTO[] = [
    {
      id: "00000000-0000-4000-8000-0000000g1001",
      condition_case_id: caseId,
      patient_id: patientId,
      value_mg_dl: 112,
      value_mmol_l: toMmolL(112),
      original_value: 112,
      original_unit: "mg/dL",
      measured_at: iso(0.2),
      context: "fasting",
      source_device: "Glucometer (synthetic)",
      verification_status: "self_reported",
      recorded_by_user_id: patientId,
      recorded_by_role: "patient",
      created_at: iso(0.2),
    },
    {
      id: "00000000-0000-4000-8000-0000000g1002",
      condition_case_id: caseId,
      patient_id: patientId,
      value_mg_dl: 148,
      value_mmol_l: toMmolL(148),
      original_value: 8.2,
      original_unit: "mmol/L",
      measured_at: iso(2),
      context: "post_meal",
      source_device: "Glucometer (synthetic)",
      verification_status: "self_reported",
      recorded_by_user_id: patientId,
      recorded_by_role: "patient",
      created_at: iso(2),
    },
    {
      id: "00000000-0000-4000-8000-0000000g1003",
      condition_case_id: caseId,
      patient_id: patientId,
      value_mg_dl: 96,
      value_mmol_l: toMmolL(96),
      original_value: 96,
      original_unit: "mg/dL",
      measured_at: iso(5),
      context: "fasting",
      source_device: null,
      verification_status: "clinician_verified",
      recorded_by_user_id: clinicianId,
      recorded_by_role: "clinician",
      created_at: iso(5),
    },
  ];

  const profile: DiabetesProfileDTO = {
    condition_case_id: caseId,
    patient_id: patientId,
    diabetes_type: "type_2",
    diagnosis_date: "2023-05-15",
    target_fasting_min: 80,
    target_fasting_max: 130,
    verification_status: "clinician_verified",
    recorded_by_user_id: clinicianId,
    recorded_by_role: "clinician",
    monitoring_plan: {
      id: "00000000-0000-4000-8000-0000000p1001",
      condition_case_id: caseId,
      frequency_instructions: "Fasting check each morning + post-meal check twice weekly (synthetic).",
      defined_by_clinician_id: clinicianId,
      created_at: iso(30),
      updated_at: iso(5),
    },
    created_at: iso(30),
    updated_at: iso(5),
  };

  return {
    profile,
    readings,
    trends: computeMockTrends(caseId, readings, 14, 80, 130, now),
    hba1c: [
      {
        id: "00000000-0000-4000-8000-0000000h1001",
        condition_case_id: caseId,
        patient_id: patientId,
        value_percent: 7.1,
        test_date: isoDate(-21),
        source_document_id: documentId,
        observation_id: null,
        verification_status: "clinician_verified",
        recorded_by_user_id: clinicianId,
        recorded_by_role: "clinician",
        created_at: iso(21),
      },
    ],
    symptoms: [
      {
        id: "00000000-0000-4000-8000-0000000s1001",
        condition_case_id: caseId,
        patient_id: patientId,
        symptom_name: "Mild morning thirst (synthetic)",
        severity_grade: 2,
        onset_at: iso(3),
        patient_note: "Reported after fasting check.",
        verification_status: "self_reported",
        recorded_by_user_id: patientId,
        recorded_by_role: "patient",
        created_at: iso(3),
      },
    ],
    followUps: [
      {
        id: "00000000-0000-4000-8000-0000000f1001",
        condition_case_id: caseId,
        patient_id: patientId,
        due_date: isoDate(14),
        outstanding_test: "Quarterly HbA1c & lipid panel (synthetic)",
        pending_result: true,
        assigned_clinician_id: clinicianId,
        care_task_id: null,
        created_at: iso(10),
        updated_at: iso(10),
      },
    ],
  };
}

interface MockDiabetesOptions {
  snapshot?: DiabetesCaseSnapshot;
  reporterRole?: Extract<ActorRole, "patient" | "caregiver" | "clinician">;
}

export function createMockDiabetesApi(options: MockDiabetesOptions = {}): DiabetesApi {
  const reporterRole = options.reporterRole ?? "patient";
  let snapshot: DiabetesCaseSnapshot | null = options.snapshot ?? null;
  let counter = 0;

  const clone = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

  return {
    isMock: true,
    async loadCase(caseId, windowDays = 14) {
      snapshot ??= buildSyntheticDiabetesSnapshot(caseId);
      const trends = computeMockTrends(
        caseId,
        snapshot.readings,
        windowDays,
        snapshot.profile?.target_fasting_min ?? null,
        snapshot.profile?.target_fasting_max ?? null,
      );
      return clone({ ...snapshot, trends });
    },
    async updateProfile(caseId, body: DiabetesProfileUpdate) {
      if (reporterRole !== "clinician") {
        throw new WaselCareApiError(
          403,
          "ACCESS_DENIED_ROLE",
          "Only clinicians may modify diabetes target ranges or monitoring plans.",
        );
      }
      snapshot ??= buildSyntheticDiabetesSnapshot(caseId);
      const now = new Date().toISOString();
      const current = snapshot.profile;
      const updated: DiabetesProfileDTO = {
        condition_case_id: caseId,
        patient_id: SYNTHETIC_DIABETES_IDS.patientId,
        diabetes_type: body.diabetes_type ?? current?.diabetes_type ?? "type_2",
        diagnosis_date:
          body.diagnosis_date !== undefined ? body.diagnosis_date : (current?.diagnosis_date ?? null),
        target_fasting_min:
          body.target_fasting_min !== undefined
            ? body.target_fasting_min
            : (current?.target_fasting_min ?? null),
        target_fasting_max:
          body.target_fasting_max !== undefined
            ? body.target_fasting_max
            : (current?.target_fasting_max ?? null),
        verification_status: "clinician_verified",
        recorded_by_user_id: SYNTHETIC_DIABETES_IDS.clinicianId,
        recorded_by_role: "clinician",
        monitoring_plan:
          body.frequency_instructions !== undefined
            ? {
                id: current?.monitoring_plan?.id ?? "mock-plan-1",
                condition_case_id: caseId,
                frequency_instructions: body.frequency_instructions,
                defined_by_clinician_id: SYNTHETIC_DIABETES_IDS.clinicianId,
                created_at: current?.monitoring_plan?.created_at ?? now,
                updated_at: now,
              }
            : (current?.monitoring_plan ?? null),
        created_at: current?.created_at ?? now,
        updated_at: now,
      };
      snapshot.profile = updated;
      return clone(updated);
    },
    async createGlucoseReading(caseId, body: GlucoseReadingCreate) {
      if (body.value <= 0) {
        throw new WaselCareApiError(400, "VALIDATION_ERROR", "Glucose value must be > 0.");
      }
      snapshot ??= buildSyntheticDiabetesSnapshot(caseId);
      counter += 1;
      const now = new Date().toISOString();
      const mgDl = toMgDl(body.value, body.unit);
      const reading: GlucoseReadingDTO = {
        id: `mock-glucose-${counter}`,
        condition_case_id: caseId,
        patient_id: SYNTHETIC_DIABETES_IDS.patientId,
        value_mg_dl: mgDl,
        value_mmol_l: toMmolL(mgDl),
        original_value: body.value,
        original_unit: body.unit,
        measured_at: body.measured_at ?? now,
        context: body.context,
        source_device: body.source_device ?? null,
        verification_status: reporterRole === "clinician" ? "clinician_verified" : "self_reported",
        recorded_by_user_id: `mock-${reporterRole}`,
        recorded_by_role: reporterRole,
        created_at: now,
      };
      snapshot.readings = [reading, ...snapshot.readings];
      return clone(reading);
    },
    async createHbA1c(caseId, body: HbA1cRecordCreate) {
      if (body.value_percent <= 0) {
        throw new WaselCareApiError(400, "VALIDATION_ERROR", "HbA1c must be > 0.");
      }
      snapshot ??= buildSyntheticDiabetesSnapshot(caseId);
      counter += 1;
      const now = new Date().toISOString();
      const rec: HbA1cRecordDTO = {
        id: `mock-hba1c-${counter}`,
        condition_case_id: caseId,
        patient_id: SYNTHETIC_DIABETES_IDS.patientId,
        value_percent: body.value_percent,
        test_date: body.test_date,
        source_document_id: body.source_document_id ?? null,
        observation_id: body.observation_id ?? null,
        verification_status: reporterRole === "clinician" ? "clinician_verified" : "self_reported",
        recorded_by_user_id: `mock-${reporterRole}`,
        recorded_by_role: reporterRole,
        created_at: now,
      };
      snapshot.hba1c = [rec, ...snapshot.hba1c];
      return clone(rec);
    },
    async createSymptom(caseId, body: DiabetesSymptomReportCreate) {
      snapshot ??= buildSyntheticDiabetesSnapshot(caseId);
      counter += 1;
      const now = new Date().toISOString();
      const report: DiabetesSymptomReportDTO = {
        id: `mock-diabetes-symptom-${counter}`,
        condition_case_id: caseId,
        patient_id: SYNTHETIC_DIABETES_IDS.patientId,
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
