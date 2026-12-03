/**
 * Shared TypeScript contracts synchronized with docs/contracts/shared-schemas.md
 * and backend/app/shared/. Owned by Member 1.
 */

export type ActorRole =
  | "patient"
  | "clinician"
  | "pharmacist"
  | "caregiver"
  | "clinic_staff"
  | "admin"
  | "insurer_reviewer";

export type OrganizationType =
  | "clinic"
  | "hospital"
  | "pharmacy"
  | "laboratory"
  | "insurer";

export type VerificationStatus =
  | "self_reported"
  | "ai_extracted"
  | "patient_confirmed"
  | "clinician_verified"
  | "rejected";

export type AIOutputStatus = "draft" | "needs_review" | "approved" | "rejected";

export type ProvenanceSourceType =
  | "patient_input"
  | "clinician_entry"
  | "pharmacist_entry"
  | "document_extraction"
  | "ai_generated"
  | "external_import";

export type DataCategory =
  | "profile"
  | "allergies"
  | "general_conditions"
  | "observations"
  | "documents"
  | "medications"
  | "prescriptions"
  | "encounters"
  | "care_tasks"
  | "appointments"
  | "cancer"
  | "diabetes";

export type GrantType =
  | "caregiver_delegation"
  | "clinician_share"
  | "organization_share"
  | "claim_evidence";

export type AccessPurpose =
  | "self_management"
  | "treatment"
  | "dispensing"
  | "caregiver_support"
  | "care_coordination"
  | "audit_review";

export interface SourceReferenceDTO {
  document_id: string;
  page_number?: number | null;
  section?: string | null;
  text_span?: string | null;
}

export interface ProvenanceMetadata {
  recorded_by_user_id: string;
  recorded_by_role: ActorRole;
  organization_id?: string | null;
  source_type: ProvenanceSourceType;
  source_id?: string | null;
  source_reference?: SourceReferenceDTO | null;
  verification_status: VerificationStatus;
  data_category: DataCategory;
  created_at: string;
  updated_at: string;
  effective_at?: string | null;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface ErrorDetail {
  code: string;
  message: string;
  details: Record<string, unknown>;
  request_id: string;
  timestamp: string;
}

export interface ErrorResponse {
  error: ErrorDetail;
}

export interface UserDTO {
  id: string;
  email: string | null;
  phone: string | null;
  display_name: string;
  account_status: string;
  created_at: string;
}

export interface OrganizationMembershipDTO {
  id: string;
  user_id: string;
  organization_id: string;
  organization_name: string | null;
  organization_type: OrganizationType | null;
  role: ActorRole;
  status: string;
  joined_at: string;
}

export interface AuthSessionDTO {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_seconds: number;
  user: UserDTO;
  memberships: OrganizationMembershipDTO[];
}

export interface ConditionSlotProps {
  patientId: string;
  caseId: string;
  moduleType: "cancer" | "diabetes";
  viewerMode: "patient" | "clinician" | "caregiver";
  canEdit: boolean;
}
