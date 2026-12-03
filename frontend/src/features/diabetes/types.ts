import type { ActorRole, VerificationStatus } from "@/lib/types/contracts";

export type DiabetesType = "type_1" | "type_2" | "gestational" | "other";
export type GlucoseUnit = "mg/dL" | "mmol/L";
export type GlucoseContext = "fasting" | "pre_meal" | "post_meal" | "bedtime" | "random";
export type TrendWindowDays = 7 | 14 | 30;

export interface DiabetesMonitoringPlanDTO {
  id: string;
  condition_case_id: string;
  frequency_instructions: string;
  defined_by_clinician_id: string;
  created_at: string;
  updated_at: string;
}

export interface DiabetesProfileDTO {
  condition_case_id: string;
  patient_id: string;
  diabetes_type: DiabetesType;
  diagnosis_date: string | null;
  target_fasting_min: number | null;
  target_fasting_max: number | null;
  verification_status: VerificationStatus;
  recorded_by_user_id: string;
  recorded_by_role: ActorRole;
  monitoring_plan: DiabetesMonitoringPlanDTO | null;
  created_at: string;
  updated_at: string;
}

export interface DiabetesProfileUpdate {
  diabetes_type?: DiabetesType;
  diagnosis_date?: string | null;
  target_fasting_min?: number | null;
  target_fasting_max?: number | null;
  frequency_instructions?: string;
}

export interface GlucoseReadingDTO {
  id: string;
  condition_case_id: string;
  patient_id: string;
  value_mg_dl: number;
  value_mmol_l: number;
  original_value: number;
  original_unit: GlucoseUnit;
  measured_at: string;
  context: GlucoseContext;
  source_device: string | null;
  verification_status: VerificationStatus;
  recorded_by_user_id: string;
  recorded_by_role: ActorRole;
  created_at: string;
}

export interface GlucoseReadingCreate {
  value: number;
  unit: GlucoseUnit;
  measured_at?: string;
  context: GlucoseContext;
  source_device?: string | null;
}

export interface GlucoseTrendStatsDTO {
  condition_case_id: string;
  window_days: number;
  as_of: string;
  reading_count: number;
  min_mg_dl: number | null;
  max_mg_dl: number | null;
  avg_mg_dl: number | null;
  min_mmol_l: number | null;
  max_mmol_l: number | null;
  avg_mmol_l: number | null;
  target_min_mg_dl: number | null;
  target_max_mg_dl: number | null;
  in_range_count: number;
  below_range_count: number;
  above_range_count: number;
  latest_reading: GlucoseReadingDTO | null;
}

export interface GlucoseReadingListResponse {
  items: GlucoseReadingDTO[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
  trends: GlucoseTrendStatsDTO;
}

export interface HbA1cRecordDTO {
  id: string;
  condition_case_id: string;
  patient_id: string;
  value_percent: number;
  test_date: string;
  source_document_id: string | null;
  observation_id: string | null;
  verification_status: VerificationStatus;
  recorded_by_user_id: string;
  recorded_by_role: ActorRole;
  created_at: string;
}

export interface HbA1cRecordCreate {
  value_percent: number;
  test_date: string;
  source_document_id?: string | null;
  observation_id?: string | null;
}

export interface DiabetesSymptomReportDTO {
  id: string;
  condition_case_id: string;
  patient_id: string;
  symptom_name: string;
  severity_grade: number;
  onset_at: string | null;
  patient_note: string | null;
  verification_status: VerificationStatus;
  recorded_by_user_id: string;
  recorded_by_role: ActorRole;
  created_at: string;
}

export interface DiabetesSymptomReportCreate {
  symptom_name: string;
  severity_grade: number;
  onset_at?: string | null;
  patient_note?: string | null;
}

export interface DiabetesFollowUpDTO {
  id: string;
  condition_case_id: string;
  patient_id: string;
  due_date: string;
  outstanding_test: string;
  pending_result: boolean;
  assigned_clinician_id: string;
  care_task_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface DiabetesCaseSnapshot {
  profile: DiabetesProfileDTO | null;
  readings: GlucoseReadingDTO[];
  trends: GlucoseTrendStatsDTO;
  hba1c: HbA1cRecordDTO[];
  symptoms: DiabetesSymptomReportDTO[];
  followUps: DiabetesFollowUpDTO[];
}
