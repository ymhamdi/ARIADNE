import type { AIOutputStatus, DataCategory } from "@/lib/types/contracts";

export interface CitationDTO {
  document_id: string;
  page_number?: number | null;
  section?: string | null;
  text_span?: string | null;
  source_id?: string | null;
  data_category: DataCategory;
}

export interface CitedQAResponseDTO {
  generation_id: string;
  patient_id: string;
  question: string;
  answer: string;
  citations: CitationDTO[];
  ai_status: AIOutputStatus;
  is_draft: boolean;
  draft_banner: string;
  insufficient_evidence: boolean;
  uncertainty_note?: string | null;
  model_provider: string;
  model_name: string;
  prompt_version: string;
  allowed_categories: DataCategory[];
  created_at: string;
}

export interface AIExplanationDTO {
  generation_id: string;
  patient_id: string;
  plain_summary: string;
  key_takeaways: string[];
  questions_for_doctor: string[];
  citations: CitationDTO[];
  ai_status: AIOutputStatus;
  is_draft: boolean;
  draft_banner: string;
  insufficient_evidence: boolean;
  uncertainty_note?: string | null;
  model_provider: string;
  model_name: string;
  prompt_version: string;
  created_at: string;
}

export interface AIGenerationDTO {
  generation_id: string;
  patient_id: string;
  capability_name: string;
  model_provider: string;
  model_name: string;
  prompt_version: string;
  ai_status: AIOutputStatus;
  is_draft: boolean;
  draft_banner: string;
  output: Record<string, unknown>;
  citations: CitationDTO[];
  uncertainty_note?: string | null;
  reviewed_by_user_id?: string | null;
  reviewed_at?: string | null;
  review_comment?: string | null;
  created_at: string;
}

export interface CoordinationFlagDTO {
  flag_id: string;
  flag_type: "missing_followup" | "status_unknown" | "medication_inconsistency";
  severity: "info" | "attention";
  title: string;
  description: string;
  status_label: string;
  data_category: DataCategory;
  citations: CitationDTO[];
  requires_human_review: boolean;
}

export interface CoordinationFlagsResponseDTO {
  generation_id: string;
  patient_id: string;
  ai_status: AIOutputStatus;
  is_draft: boolean;
  draft_banner: string;
  flags: CoordinationFlagDTO[];
  model_provider: string;
  model_name: string;
  prompt_version: string;
  created_at: string;
}
