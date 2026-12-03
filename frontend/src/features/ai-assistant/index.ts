export { AIStatusBadge } from "@/components/ui";
export { AIAssistantSlot } from "./AIAssistantSlot";
export { CitationList } from "./CitationList";
export { ConsultationPrepCard } from "./ConsultationPrepCard";
export { HandoverDraftPanel } from "./HandoverDraftPanel";
export { PatientQAPanel } from "./PatientQAPanel";
export {
  askPatientQuestion,
  explainPlainLanguage,
  fetchCoordinationFlags,
  generateConsultationPrep,
  generateHandoverDraft,
  reviewAIOutput,
} from "./api";
export type {
  AIExplanationDTO,
  AIGenerationDTO,
  CitationDTO,
  CitedQAResponseDTO,
  CoordinationFlagDTO,
  CoordinationFlagsResponseDTO,
} from "./types";
