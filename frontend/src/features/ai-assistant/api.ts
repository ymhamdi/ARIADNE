import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type {
  AIExplanationDTO,
  AIGenerationDTO,
  CitedQAResponseDTO,
  CoordinationFlagsResponseDTO,
} from "./types";

export async function askPatientQuestion(
  patientId: string,
  payload: { question: string; top_k?: number; language?: "en" | "fr" | "ar" },
  ctx: ApiClientContext = {},
): Promise<CitedQAResponseDTO> {
  return apiRequest<CitedQAResponseDTO>(
    `/ai/patients/${patientId}/qa`,
    { method: "POST", body: JSON.stringify(payload) },
    ctx,
  );
}

export async function explainPlainLanguage(
  patientId: string,
  payload: {
    source_text?: string;
    document_id?: string;
    page_number?: number;
    language?: "en" | "fr" | "ar";
  },
  ctx: ApiClientContext = {},
): Promise<AIExplanationDTO> {
  return apiRequest<AIExplanationDTO>(
    `/ai/patients/${patientId}/explain`,
    { method: "POST", body: JSON.stringify(payload) },
    ctx,
  );
}

export async function generateConsultationPrep(
  patientId: string,
  payload: {
    encounter_focus?: string;
    include_condition_case_ids?: string[];
    language?: "en" | "fr" | "ar";
  } = {},
  ctx: ApiClientContext = {},
): Promise<AIGenerationDTO> {
  return apiRequest<AIGenerationDTO>(
    `/ai/patients/${patientId}/consultation-prep`,
    { method: "POST", body: JSON.stringify(payload) },
    ctx,
  );
}

export async function generateHandoverDraft(
  patientId: string,
  payload: {
    target_specialty?: string;
    purpose_note?: string;
    language?: "en" | "fr" | "ar";
  } = {},
  ctx: ApiClientContext = {},
): Promise<AIGenerationDTO> {
  return apiRequest<AIGenerationDTO>(
    `/ai/patients/${patientId}/handover-draft`,
    { method: "POST", body: JSON.stringify(payload) },
    ctx,
  );
}

export async function reviewAIOutput(
  generationId: string,
  payload: { decision: "approved" | "rejected"; comment?: string },
  ctx: ApiClientContext = {},
): Promise<AIGenerationDTO> {
  return apiRequest<AIGenerationDTO>(
    `/ai/outputs/${generationId}/review`,
    { method: "POST", body: JSON.stringify(payload) },
    ctx,
  );
}

export async function fetchCoordinationFlags(
  patientId: string,
  ctx: ApiClientContext = {},
): Promise<CoordinationFlagsResponseDTO> {
  return apiRequest<CoordinationFlagsResponseDTO>(
    `/ai/patients/${patientId}/coordination-flags`,
    { method: "GET" },
    ctx,
  );
}
