/**
 * TypeScript mirror of docs/API.md (REST contract). Field names are the exact snake_case JSON names.
 * Python source of truth: backend/app/schemas/*.py — keep both in sync (contract changes go
 * through the lead, see PROJECT_STATUS.md "Contract change requests").
 *
 * Conventions: integer ids; `IsoDate` = "YYYY-MM-DD"; `IsoDateTime` = ISO-8601 UTC with offset.
 * Every enum is exported twice: as a readonly array (for selects / iteration) and as a union type.
 */

export type IsoDate = string;
export type IsoDateTime = string;

/* ------------------------------------------------------------------------------------------------
 * 0. Enumerations (backend/app/models/enums.py)
 * --------------------------------------------------------------------------------------------- */

export const ROLES = ['patient', 'doctor', 'caregiver', 'admin'] as const;
export type Role = (typeof ROLES)[number];

export const DOCTOR_VERIFICATIONS = ['pending', 'verified', 'rejected'] as const;
export type DoctorVerification = (typeof DOCTOR_VERIFICATIONS)[number];

export const CENTER_VERIFICATIONS = [
  'synthetic_demo',
  'unverified',
  'verified',
  'rejected',
] as const;
export type CenterVerification = (typeof CENTER_VERIFICATIONS)[number];

export const CENTER_TYPES = [
  'public_hospital',
  'private_clinic',
  'primary_care_center',
  'medical_office',
  'laboratory',
  'imaging_center',
] as const;
export type CenterType = (typeof CENTER_TYPES)[number];

export const SERVICE_TYPES = [
  'consultation',
  'laboratory_test',
  'imaging',
  'follow_up_program',
  'other',
] as const;
export type ServiceType = (typeof SERVICE_TYPES)[number];

export const PREFERENCE_CODES = [
  'public_transport',
  'wheelchair_access',
  'telemedicine',
  'cnam_convention',
  'parking',
  'language_ar',
  'language_fr',
  'language_en',
] as const;
export type PreferenceCode = (typeof PREFERENCE_CODES)[number];

export const DOCUMENT_CATEGORIES = [
  'medical_report',
  'lab_result',
  'prescription',
  'exam_report',
  'other',
] as const;
export type DocumentCategory = (typeof DOCUMENT_CATEGORIES)[number];

export const TEXT_SOURCES = ['none', 'manual', 'pdf_text', 'ocr'] as const;
export type TextSource = (typeof TEXT_SOURCES)[number];

export const OCR_STATUSES = [
  'not_needed',
  'done',
  'unavailable',
  'failed',
  'no_text_found',
] as const;
export type OcrStatus = (typeof OCR_STATUSES)[number];

export const CONSULTATION_STATUSES = ['planned', 'done', 'cancelled'] as const;
export type ConsultationStatus = (typeof CONSULTATION_STATUSES)[number];

export const RECORD_SOURCES = ['patient', 'clinician'] as const;
export type RecordSource = (typeof RECORD_SOURCES)[number];

export const CARE_PLAN_STATUSES = ['active', 'completed', 'cancelled'] as const;
export type CarePlanStatus = (typeof CARE_PLAN_STATUSES)[number];

export const APPOINTMENT_STATUSES = [
  'planned',
  'confirmed',
  'done',
  'cancelled',
  'missed',
] as const;
export type AppointmentStatus = (typeof APPOINTMENT_STATUSES)[number];

export const APPOINTMENT_KINDS = ['patient_recorded', 'simulated_demo'] as const;
export type AppointmentKind = (typeof APPOINTMENT_KINDS)[number];

export const PREPARATION_STATUSES = ['draft', 'ready'] as const;
export type PreparationStatus = (typeof PREPARATION_STATUSES)[number];

export const PREP_ORIGINS = ['patient', 'document', 'consultation', 'ai'] as const;
export type PrepOrigin = (typeof PREP_ORIGINS)[number];

/** Computed by the server: active = not revoked and not expired. */
export const GRANT_STATUSES = ['active', 'expired', 'revoked'] as const;
export type GrantStatus = (typeof GRANT_STATUSES)[number];

export const AI_KINDS = ['navigator', 'document_summary', 'consultation_prep'] as const;
export type AIKind = (typeof AI_KINDS)[number];

export const AI_STATUSES = ['ok', 'invalid_output', 'unavailable', 'timeout', 'error'] as const;
export type AIStatus = (typeof AI_STATUSES)[number];

export const AUDIT_OUTCOMES = ['success', 'denied', 'error'] as const;
export type AuditOutcome = (typeof AUDIT_OUTCOMES)[number];

export const LANGUAGES = ['fr', 'en', 'ar'] as const;
export type Language = (typeof LANGUAGES)[number];

/* ------------------------------------------------------------------------------------------------
 * Shared envelopes
 * --------------------------------------------------------------------------------------------- */

/** 422 `validation_error` details. */
export interface ValidationErrorDetail {
  field: string;
  message: string;
}

/** Body of every non-2xx response. */
export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
}

/** Paginated list (`?limit=&offset=`, default 50/0, max 200). */
export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface PageParams {
  limit?: number;
  offset?: number;
}

/* ------------------------------------------------------------------------------------------------
 * 1. Health & AI status
 * --------------------------------------------------------------------------------------------- */

export interface HealthOut {
  status: 'ok';
  database: 'ok' | 'error';
  version: string;
  environment: string;
}

export interface AIStatusOut {
  ollama_reachable: boolean;
  model: string;
  model_available: boolean;
  ollama_version: string | null;
  message: string;
}

/* ------------------------------------------------------------------------------------------------
 * 2. Authentication & account
 * --------------------------------------------------------------------------------------------- */

/** Roles that can self-register (admins are created by the seed script / CLI only). */
export const REGISTRABLE_ROLES = ['patient', 'doctor', 'caregiver'] as const;
export type RegistrableRole = (typeof REGISTRABLE_ROLES)[number];

export interface RegisterIn {
  email: string;
  /** 10–72 bytes, at least one letter and one digit. */
  password: string;
  /** 2–120 characters. */
  full_name: string;
  role: RegistrableRole;
  phone?: string | null;
  preferred_language?: Language;
  /** Required when role = "doctor". */
  specialty_code?: string | null;
  license_number?: string | null;
}

export interface LoginIn {
  email: string;
  password: string;
}

export interface PatientProfileOut {
  birth_year: number | null;
  governorate: string | null;
  city: string | null;
  accessibility_needs: PreferenceCode[];
}

export interface DoctorProfileOut {
  specialty_code: string | null;
  specialty_name: string | null;
  license_number: string | null;
  verification_status: DoctorVerification;
  verified_at: IsoDateTime | null;
  practice_center_id: number | null;
  practice_center_name: string | null;
}

export interface UserOut {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  phone: string | null;
  preferred_language: Language;
  created_at: IsoDateTime;
  last_login_at: IsoDateTime | null;
  patient_profile: PatientProfileOut | null;
  doctor_profile: DoctorProfileOut | null;
}

export interface TokenOut {
  access_token: string;
  token_type: 'bearer';
  /** Seconds. */
  expires_in: number;
  user: UserOut;
}

export interface UserUpdate {
  full_name?: string;
  phone?: string | null;
  preferred_language?: Language;
  patient_profile?: Partial<PatientProfileOut>;
}

export interface PasswordChangeIn {
  current_password: string;
  new_password: string;
}

export interface AccountDeleteIn {
  password: string;
}

/* ------------------------------------------------------------------------------------------------
 * 3. Healthcare directory
 * --------------------------------------------------------------------------------------------- */

export type DirectoryLanguage = 'ar' | 'fr' | 'en';

export interface SpecialtyOut {
  code: string;
  name_fr: string;
  name_en: string;
  name_ar: string;
}

export interface GovernorateOut {
  name: string;
  name_ar: string;
  latitude: number;
  longitude: number;
}

export interface ServiceOut {
  id: number;
  center_id: number;
  specialty_code: string;
  specialty_name: string;
  name: string;
  service_type: ServiceType;
  description: string | null;
  /** null = unknown ("Information non disponible"), never "no". */
  telemedicine_available: boolean | null;
  appointment_required: boolean | null;
  availability_info: string | null;
  /** Availability is "verified" only when this is set. */
  availability_verified_at: IsoDateTime | null;
  is_active: boolean;
}

export interface CenterOut {
  id: number;
  name: string;
  center_type: CenterType;
  governorate: string;
  city: string;
  address: string | null;
  phone: string | null;
  email: string | null;
  latitude: number | null;
  longitude: number | null;
  coordinates_are_approximate: boolean;
  languages: DirectoryLanguage[];
  /** For every boolean attribute: null = unknown ("Information non disponible"), never "no". */
  wheelchair_accessible: boolean | null;
  public_transport_accessible: boolean | null;
  public_transport_info: string | null;
  parking_available: boolean | null;
  opening_hours: string | null;
  cnam_convention: boolean | null;
  cost_info: string | null;
  source: string;
  source_url: string | null;
  verification_status: CenterVerification;
  verified_at: IsoDateTime | null;
  verification_note: string | null;
  is_active: boolean;
  services: ServiceOut[];
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

/** Query parameters of GET /directory/centers. */
export interface CenterFilters extends PageParams {
  governorate?: string;
  city?: string;
  /** Specialty code. */
  specialty?: string;
  service_type?: ServiceType;
  center_type?: CenterType;
  wheelchair?: boolean;
  public_transport?: boolean;
  telemedicine?: boolean;
  cnam?: boolean;
  language?: DirectoryLanguage;
  /** Name / address text search. */
  q?: string;
  verification?: CenterVerification;
}

/* ------------------------------------------------------------------------------------------------
 * 4. AI Care Navigator
 * --------------------------------------------------------------------------------------------- */

export interface StructuredCriteriaIn {
  specialty_code?: string | null;
  location?: string | null;
  preferences?: PreferenceCode[];
  service_type?: ServiceType | null;
}

/** Exactly one of `query` (AI mode, 3–500 chars) or `criteria` (structured mode, no LLM). */
export type NavigatorSearchIn =
  { query: string; criteria?: never } | { criteria: StructuredCriteriaIn; query?: never };

export interface MissingInformation {
  field: 'service' | 'location';
  question: string;
}

export const SEARCH_STATUSES = ['ready', 'needs_more_information', 'out_of_scope'] as const;
export type SearchStatus = (typeof SEARCH_STATUSES)[number];

export interface SearchCriteria {
  /** French display name, e.g. "Cardiologie". */
  requested_service: string | null;
  /** Taxonomy code, e.g. "cardiology". */
  requested_service_code: string | null;
  /** Normalised display, e.g. "Tunis". */
  location: string | null;
  location_resolved: boolean;
  /** Governorates actually searched. */
  governorates: string[];
  preferences: PreferenceCode[];
  missing_information: MissingInformation[];
  search_status: SearchStatus;
}

export interface MatchReason {
  criterion: 'service' | 'location' | PreferenceCode;
  /** null = unknown in the directory. */
  matched: boolean | null;
  label: string;
  /** The stored value that justifies the match. */
  evidence: string | null;
}

export interface NavigatorResult {
  center: CenterOut;
  matched_service_ids: number[];
  match_reasons: MatchReason[];
  score: number;
  distance_km: number | null;
  in_requested_location: boolean;
}

export const NOTICE_LEVELS = ['info', 'warning', 'safety'] as const;
export type NoticeLevel = (typeof NOTICE_LEVELS)[number];

/** Notice codes listed in docs/API.md §4 (the server may add new ones: keep `string`). */
export const NOTICE_CODES = [
  'synthetic_data',
  'no_verified_match',
  'nearby_results',
  'availability_not_verified',
  'emergency_info',
  'no_diagnosis',
  'first_line_suggestion',
  'out_of_scope',
  'location_unresolved',
] as const;
export type KnownNoticeCode = (typeof NOTICE_CODES)[number];

export interface Notice {
  code: KnownNoticeCode | (string & {});
  level: NoticeLevel;
  message: string;
}

export interface AIMeta {
  model: string;
  prompt_version: string;
  latency_ms: number;
}

export interface NavigatorResponse {
  mode: 'ai' | 'structured';
  interaction_id: number | null;
  criteria: SearchCriteria;
  results: NavigatorResult[];
  nearby_results: NavigatorResult[];
  notices: Notice[];
  ai: AIMeta | null;
}

/* ------------------------------------------------------------------------------------------------
 * 5. Medical documents
 * --------------------------------------------------------------------------------------------- */

/** Accepted upload types (checked server-side by magic bytes). */
export const ACCEPTED_DOCUMENT_MIME_TYPES = [
  'application/pdf',
  'image/jpeg',
  'image/png',
  'image/webp',
] as const;

export interface DocumentOut {
  id: number;
  patient_id: number;
  title: string;
  category: DocumentCategory;
  document_date: IsoDate | null;
  notes: string | null;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  sha256: string;
  text_source: TextSource;
  ocr_status: OcrStatus;
  has_text: boolean;
  consultation_id: number | null;
  has_ai_summary: boolean;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

/** Verbatim excerpt verified in the document text. */
export interface GroundedItem {
  text: string;
  quote: string;
}

export interface DocumentGrounding {
  items_total: number;
  items_verified: number;
  items_rejected: number;
}

export interface DocumentAISummary {
  summary: string;
  key_points: GroundedItem[];
  dates: GroundedItem[];
  limitations: string[];
  grounding: DocumentGrounding;
  model: string;
  prompt_version: string;
  generated_at: IsoDateTime;
  disclaimer: string;
}

export interface DocumentDetailOut extends DocumentOut {
  text_content: string | null;
  ai_summary: DocumentAISummary | null;
}

/** PATCH /documents/{id}. Changing `text_content` sets text_source="manual" and clears ai_summary. */
export interface DocumentUpdate {
  title?: string;
  category?: DocumentCategory;
  document_date?: IsoDate | null;
  notes?: string | null;
  consultation_id?: number | null;
  text_content?: string | null;
}

/** Multipart fields of POST /documents (`file`, `title` and `category` are required). */
export interface DocumentUploadIn {
  file: File | Blob;
  title: string;
  category: DocumentCategory;
  document_date?: IsoDate | null;
  notes?: string | null;
  consultation_id?: number | null;
  manual_text?: string | null;
}

/** Query parameters of GET /documents. */
export interface DocumentFilters {
  category?: DocumentCategory;
  q?: string;
  consultation_id?: number;
}

export type FileDisposition = 'inline' | 'attachment';

/* ------------------------------------------------------------------------------------------------
 * 6. Consultation preparation
 * --------------------------------------------------------------------------------------------- */

export interface PrepSymptomIn {
  /** 2–300 characters. */
  text: string;
  started_on?: IsoDate | null;
  notes?: string | null;
}

/**
 * Reference ids given to the model: "R" (reason), "S1…" symptoms, "Q1…" questions,
 * "I1…" info_to_share, "D<document_id>", "C<consultation_id>".
 */
export interface PreparationInputs {
  reason?: string | null;
  /** ≤ 15 */
  symptoms: PrepSymptomIn[];
  /** ≤ 15 */
  questions: string[];
  /** ≤ 15 */
  info_to_share: string[];
  /** ≤ 10 */
  document_ids: number[];
  /** ≤ 10 */
  consultation_ids: number[];
}

export interface PrepItem {
  id: string;
  text: string;
  origin: PrepOrigin;
  refs: string[];
  quote: string | null;
  edited: boolean;
}

export interface PreparationContent {
  summary: string;
  reason: PrepItem | null;
  symptoms: PrepItem[];
  history: PrepItem[];
  questions: PrepItem[];
  to_communicate: PrepItem[];
  gaps: PrepItem[];
}

export interface PreparationValidation {
  items_total: number;
  items_rejected: number;
  warnings: string[];
}

export interface PreparationOut {
  id: number;
  patient_id: number;
  title: string;
  appointment_id: number | null;
  status: PreparationStatus;
  inputs: PreparationInputs;
  ai_draft: PreparationContent | null;
  content: PreparationContent | null;
  ai: AIMeta | null;
  validation: PreparationValidation | null;
  generated_at: IsoDateTime | null;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

export interface PreparationCreate {
  /** 2–200 characters. */
  title: string;
  appointment_id?: number | null;
  inputs: PreparationInputs;
}

export interface PreparationUpdate {
  title?: string;
  appointment_id?: number | null;
  inputs?: PreparationInputs;
  content?: PreparationContent;
  status?: PreparationStatus;
}

/* ------------------------------------------------------------------------------------------------
 * 7. Care continuity
 * --------------------------------------------------------------------------------------------- */

export interface ConsultationOut {
  id: number;
  patient_id: number;
  doctor_id: number | null;
  doctor_name: string | null;
  center_id: number | null;
  center_name: string | null;
  provider_name: string | null;
  specialty_code: string | null;
  consulted_at: IsoDateTime;
  reason: string | null;
  notes: string | null;
  outcome_summary: string | null;
  status: ConsultationStatus;
  source: RecordSource;
  is_simulated: boolean;
  document_ids: number[];
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

export interface ConsultationCreate {
  consulted_at: IsoDateTime;
  provider_name?: string | null;
  specialty_code?: string | null;
  center_id?: number | null;
  reason?: string | null;
  notes?: string | null;
  outcome_summary?: string | null;
  status?: ConsultationStatus;
}

/** Not spelled out in docs/API.md: assumed to be a partial ConsultationCreate. */
export type ConsultationUpdate = Partial<ConsultationCreate>;

export interface CarePlanOut {
  id: number;
  patient_id: number;
  consultation_id: number | null;
  /** null when the author's account was deleted (author_name is kept). */
  author_id: number | null;
  author_name: string;
  author_role: 'doctor' | 'patient';
  title: string;
  instructions: string;
  follow_up_date: IsoDate | null;
  status: CarePlanStatus;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

export interface CarePlanCreate {
  /** 2–200 characters. */
  title: string;
  /** 1–2000 characters. */
  instructions: string;
  follow_up_date?: IsoDate | null;
  consultation_id?: number | null;
  status?: CarePlanStatus;
}

/**
 * Not spelled out in docs/API.md: assumed to be a partial CarePlanCreate. Patients may change only
 * `status` of clinician-authored items (403 `clinician_item_readonly`).
 */
export type CarePlanUpdate = Partial<CarePlanCreate>;

export interface AppointmentOut {
  id: number;
  patient_id: number;
  care_plan_id: number | null;
  center_id: number | null;
  center_name: string | null;
  provider_name: string | null;
  specialty_code: string | null;
  scheduled_at: IsoDateTime;
  status: AppointmentStatus;
  /** WASSEL CARE never books real appointments: patient records or demo data only. */
  kind: AppointmentKind;
  notes: string | null;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

export interface AppointmentCreate {
  scheduled_at: IsoDateTime;
  provider_name?: string | null;
  center_id?: number | null;
  specialty_code?: string | null;
  care_plan_id?: number | null;
  notes?: string | null;
  status?: AppointmentStatus;
}

/** Not spelled out in docs/API.md: assumed to be a partial AppointmentCreate. */
export type AppointmentUpdate = Partial<AppointmentCreate>;

export interface AppointmentFilters {
  upcoming?: boolean;
}

export interface ReminderOut {
  id: number;
  title: string;
  remind_at: IsoDateTime;
  appointment_id: number | null;
  care_plan_id: number | null;
  is_done: boolean;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

export interface ReminderCreate {
  /** 2–200 characters. */
  title: string;
  remind_at: IsoDateTime;
  appointment_id?: number | null;
  care_plan_id?: number | null;
}

/**
 * Not spelled out in docs/API.md: assumed to be a partial ReminderCreate plus `is_done`
 * (ReminderOut exposes it and PATCH is the only way to change it).
 */
export type ReminderUpdate = Partial<ReminderCreate> & { is_done?: boolean };

export interface ReminderFilters {
  include_done?: boolean;
}

export const TIMELINE_EVENT_TYPES = [
  'consultation',
  'follow_up',
  'appointment',
  'reminder',
  'document',
] as const;
export type TimelineEventType = (typeof TIMELINE_EVENT_TYPES)[number];

export interface TimelineEvent {
  type: TimelineEventType;
  id: number;
  /** Date or datetime. */
  date: string;
  title: string;
  subtitle: string | null;
  status: string | null;
  origin: 'patient' | 'clinician' | 'simulated';
}

/* ------------------------------------------------------------------------------------------------
 * 8. Sharing — patient side
 * --------------------------------------------------------------------------------------------- */

export interface DoctorSearchItem {
  id: number;
  full_name: string;
  specialty_code: string | null;
  specialty_name: string | null;
  practice_center_name: string | null;
}

/** Exactly one of `grantee_id` / `grantee_email`. */
export interface GrantCreate {
  grantee_id?: number | null;
  grantee_email?: string | null;
  document_ids: number[];
  preparation_ids: number[];
  share_followup: boolean;
  can_download: boolean;
  /** Only allowed for doctors. */
  can_add_careplan: boolean;
  expires_at?: IsoDateTime | null;
  purpose?: string | null;
}

export interface GrantUpdate {
  document_ids?: number[];
  preparation_ids?: number[];
  share_followup?: boolean;
  can_download?: boolean;
  can_add_careplan?: boolean;
  expires_at?: IsoDateTime | null;
  purpose?: string | null;
}

export interface GranteeOut {
  id: number;
  full_name: string;
  role: 'doctor' | 'caregiver';
  specialty_name: string | null;
}

export interface GrantDocumentRef {
  id: number;
  title: string;
  category: DocumentCategory;
}

export interface GrantPreparationRef {
  id: number;
  title: string;
}

export interface GrantOut {
  id: number;
  patient_id: number;
  patient_name: string;
  grantee: GranteeOut;
  purpose: string | null;
  documents: GrantDocumentRef[];
  preparations: GrantPreparationRef[];
  share_followup: boolean;
  can_download: boolean;
  can_add_careplan: boolean;
  expires_at: IsoDateTime | null;
  revoked_at: IsoDateTime | null;
  status: GrantStatus;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

export interface GrantFilters {
  status?: GrantStatus;
}

/* ------------------------------------------------------------------------------------------------
 * 9. Shared data — doctor / caregiver side
 * --------------------------------------------------------------------------------------------- */

export interface SharedPatientSummary {
  patient_id: number;
  full_name: string;
  birth_year: number | null;
  grant: GrantOut;
  document_count: number;
  preparation_count: number;
}

export interface SharedPatientDetail {
  patient_id: number;
  full_name: string;
  birth_year: number | null;
  governorate: string | null;
  city: string | null;
  grant: GrantOut;
}

export interface FollowUpOut {
  consultations: ConsultationOut[];
  care_plans: CarePlanOut[];
  appointments: AppointmentOut[];
}

/* ------------------------------------------------------------------------------------------------
 * 10. Audit
 * --------------------------------------------------------------------------------------------- */

export interface AuditLogOut {
  id: number;
  created_at: IsoDateTime;
  actor_id: number | null;
  actor_name: string | null;
  actor_role: Role | null;
  action: string;
  resource_type: string | null;
  resource_id: number | null;
  patient_id: number | null;
  outcome: AuditOutcome;
  /** Never contains medical content (ids, flags, reasons only). */
  details: Record<string, unknown> | null;
}

/* ------------------------------------------------------------------------------------------------
 * 11. Administration
 * --------------------------------------------------------------------------------------------- */

export interface AdminAIKindStats {
  kind: AIKind;
  ok: number;
  failed: number;
  avg_latency_ms: number | null;
}

export interface AdminAuditDay {
  date: IsoDate;
  total: number;
  denied: number;
}

export interface AdminStats {
  users_by_role: Record<Role, number>;
  doctors_pending_verification: number;
  centers_total: number;
  centers_by_verification: Record<CenterVerification, number>;
  services_total: number;
  documents_total: number;
  active_grants: number;
  ai_by_kind: AdminAIKindStats[];
  audit_last_7_days: AdminAuditDay[];
  generated_at: IsoDateTime;
}

export interface AdminUserFilters extends PageParams {
  role?: Role;
  q?: string;
  is_active?: boolean;
}

/** PATCH /admin/users/{id}. */
export interface AdminUserUpdate {
  is_active: boolean;
}

export interface DoctorVerificationIn {
  status: 'verified' | 'rejected';
  note?: string | null;
}

/** Same filters as GET /directory/centers + include_inactive. */
export interface AdminCenterFilters extends CenterFilters {
  include_inactive?: boolean;
}

export interface CenterCreate {
  name: string;
  center_type: CenterType;
  /** One of the 24 governorates. */
  governorate: string;
  city: string;
  address?: string | null;
  phone?: string | null;
  email?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  coordinates_are_approximate?: boolean;
  languages?: DirectoryLanguage[];
  wheelchair_accessible?: boolean | null;
  public_transport_accessible?: boolean | null;
  public_transport_info?: string | null;
  parking_available?: boolean | null;
  opening_hours?: string | null;
  cnam_convention?: boolean | null;
  cost_info?: string | null;
  /** Required: where the information comes from. */
  source: string;
  source_url?: string | null;
  /** Default "unverified". */
  verification_status?: CenterVerification;
}

/** PUT /admin/centers/{id} — full replacement. */
export type CenterUpdate = CenterCreate & {
  // Required by the backend so a PUT can never silently reset them.
  languages: DirectoryLanguage[];
  verification_status: CenterVerification;
  is_active: boolean;
};

export interface CenterVerificationIn {
  verification_status: CenterVerification;
  note?: string | null;
  source?: string | null;
  source_url?: string | null;
}

export interface ServiceCreate {
  specialty_code: string;
  name: string;
  service_type: ServiceType;
  description?: string | null;
  telemedicine_available?: boolean | null;
  appointment_required?: boolean | null;
  availability_info?: string | null;
  /** true → availability_verified_at = now. */
  availability_verified?: boolean;
}

/** PUT /admin/services/{id} — full replacement. */
export type ServiceUpdate = ServiceCreate & {
  /** Always send it: the backend defaults a missing value to true (re-activation). */
  is_active: boolean;
};

export interface AdminAuditFilters extends PageParams {
  action?: string;
  actor_id?: number;
  patient_id?: number;
  outcome?: AuditOutcome;
}
