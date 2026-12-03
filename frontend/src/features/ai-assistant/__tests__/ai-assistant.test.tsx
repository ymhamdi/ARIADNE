import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  AIAssistantSlot,
  ConsultationPrepCard,
  HandoverDraftPanel,
  PatientQAPanel,
  type AIGenerationDTO,
  type CitedQAResponseDTO,
  type CoordinationFlagsResponseDTO,
} from "../index";

describe("AI Assistant Frontend Widgets", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders AI draft warning, cited Q&A response, and clickable citations", async () => {
    const mockQa: CitedQAResponseDTO = {
      generation_id: "gen-1",
      patient_id: "pat-1",
      question: "What medications are listed?",
      answer: "Based on your permitted records: Metformin 850 mg twice daily.",
      citations: [
        {
          document_id: "11111111-2222-3333-4444-555555555555",
          page_number: 2,
          section: "Discharge Medications",
          text_span: "Metformin 850 mg twice daily",
          data_category: "documents",
        },
      ],
      ai_status: "draft",
      is_draft: true,
      draft_banner:
        "AI DRAFT — REQUIRES HUMAN REVIEW. Not a medical diagnosis or prescription.",
      insufficient_evidence: false,
      model_provider: "mock",
      model_name: "waselcare-mock-deterministic-v1",
      prompt_version: "v1.0.0",
      allowed_categories: ["documents", "medications"],
      created_at: "2026-12-01T10:00:00Z",
    };

    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(mockQa), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    const onSelect = vi.fn();
    render(<PatientQAPanel patientId="pat-1" onCitationSelect={onSelect} />);

    expect(screen.getByText("AI Draft — Requires Human Review")).toBeInTheDocument();

    const input = screen.getByLabelText("Ask a question about permitted records");
    fireEvent.change(input, { target: { value: "What medications are listed?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask AI" }));

    await waitFor(() => {
      expect(screen.getByText(/Metformin 850 mg twice daily\./)).toBeInTheDocument();
    });

    const citationBtn = screen.getByRole("button", { name: /Doc 11111111 \(p\.2\)/i });
    fireEvent.click(citationBtn);
    expect(onSelect).toHaveBeenCalledWith(mockQa.citations[0]);
  });

  it("renders uncertainty notice when insufficient_evidence is true", () => {
    const insufficientQa: CitedQAResponseDTO = {
      generation_id: "gen-2",
      patient_id: "pat-1",
      question: "Unknown test?",
      answer: "Not found in permitted records.",
      citations: [],
      ai_status: "draft",
      is_draft: true,
      draft_banner: "AI DRAFT — REQUIRES HUMAN REVIEW.",
      insufficient_evidence: true,
      uncertainty_note: "No matching records exist in permitted scope.",
      model_provider: "mock",
      model_name: "waselcare-mock-deterministic-v1",
      prompt_version: "v1.0.0",
      allowed_categories: ["documents"],
      created_at: "2026-12-01T10:00:00Z",
    };

    render(<PatientQAPanel patientId="pat-1" initialResponse={insufficientQa} />);
    expect(screen.getByText("Insufficient Evidence in Permitted Records")).toBeInTheDocument();
    expect(screen.getByText("No matching records exist in permitted scope.")).toBeInTheDocument();
  });

  it("supports HandoverDraftPanel generation and human approval lifecycle", async () => {
    const draftPayload: AIGenerationDTO = {
      generation_id: "gen-hand-1",
      patient_id: "pat-1",
      capability_name: "handover_draft",
      model_provider: "mock",
      model_name: "waselcare-mock-deterministic-v1",
      prompt_version: "v1.0.0",
      ai_status: "draft",
      is_draft: true,
      draft_banner:
        "AI DRAFT — REQUIRES HUMAN REVIEW. Not a medical diagnosis or prescription.",
      output: {
        title: "Clinical Handover Draft — Medical Oncology",
        summary_note: "Draft compiled solely from permission-filtered records.",
        missing_or_unknown_items: ["Complete pre-cycle CBC lab check"],
      },
      citations: [
        {
          document_id: "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
          page_number: 1,
          section: "Allergies",
          text_span: "Allergy: Penicillin",
          data_category: "allergies",
        },
      ],
      created_at: "2026-12-01T10:00:00Z",
    };

    const approvedPayload: AIGenerationDTO = {
      ...draftPayload,
      ai_status: "approved",
      is_draft: false,
    };

    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(JSON.stringify(draftPayload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(approvedPayload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );

    const onReviewed = vi.fn();
    render(<HandoverDraftPanel patientId="pat-1" onReviewed={onReviewed} />);

    fireEvent.click(screen.getByRole("button", { name: "Generate Handover Draft" }));

    await waitFor(() => {
      expect(screen.getByText("Clinical Handover Draft — Medical Oncology")).toBeInTheDocument();
    });
    expect(screen.getByText("AI Draft — Requires Review")).toBeInTheDocument();
    expect(screen.getByText("Complete pre-cycle CBC lab check")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Approve Draft" }));

    await waitFor(() => {
      expect(screen.getByText("Human Approved AI Output")).toBeInTheDocument();
    });
    expect(onReviewed).toHaveBeenCalledWith(approvedPayload);
  });

  it("renders ConsultationPrepCard with non-diagnostic coordination flags and blocks pharmacist slot", () => {
    const prep: AIGenerationDTO = {
      generation_id: "gen-prep-1",
      patient_id: "pat-1",
      capability_name: "consult_prep",
      model_provider: "mock",
      model_name: "waselcare-mock-deterministic-v1",
      prompt_version: "v1.0.0",
      ai_status: "draft",
      is_draft: true,
      draft_banner: "AI DRAFT — REQUIRES HUMAN REVIEW.",
      output: {
        medications_summary: ["Metformin 850 mg"],
        suggested_questions: ["Can we review open follow-up items?"],
      },
      citations: [],
      created_at: "2026-12-01T10:00:00Z",
    };
    const flags: CoordinationFlagsResponseDTO = {
      generation_id: "gen-flags-1",
      patient_id: "pat-1",
      ai_status: "draft",
      is_draft: true,
      draft_banner: "AI DRAFT — REQUIRES HUMAN REVIEW.",
      flags: [
        {
          flag_id: "flag-1",
          flag_type: "status_unknown",
          severity: "attention",
          title: "Follow-up pending verification: Pre-cycle CBC",
          description: "Status unknown; never assumed to be patient non-compliance.",
          status_label: "Follow-up status unknown / pending human review",
          data_category: "care_tasks",
          citations: [],
          requires_human_review: true,
        },
      ],
      model_provider: "mock",
      model_name: "waselcare-mock-deterministic-v1",
      prompt_version: "v1.0.0",
      created_at: "2026-12-01T10:00:00Z",
    };

    render(
      <div>
        <ConsultationPrepCard patientId="pat-1" initialPrep={prep} initialFlags={flags} />
        <AIAssistantSlot patientId="pat-1" viewerRole="pharmacist" />
      </div>,
    );

    expect(screen.getByText("Metformin 850 mg")).toBeInTheDocument();
    expect(screen.getByText("Follow-up pending verification: Pre-cycle CBC")).toBeInTheDocument();
    expect(screen.getByText("AI Record Assistant Restricted")).toBeInTheDocument();
  });

  it("shows the records behind a handover draft before it can be approved", () => {
    render(
      <HandoverDraftPanel
        patientId="pat-1"
        initialDraft={{
          generation_id: "gen-h-2",
          patient_id: "pat-1",
          capability_name: "handover_draft",
          model_provider: "mock",
          model_name: "waselcare-mock-deterministic-v1",
          prompt_version: "v1.0.0",
          ai_status: "draft",
          is_draft: true,
          draft_banner: "AI DRAFT — REQUIRES HUMAN REVIEW.",
          output: {
            title: "Clinical Handover Draft — Endocrinology",
            allergies: [
              { substance: "Latex", reaction: "Rash", severity: "mild", verification_status: "self_reported" },
            ],
            medications: [],
            active_conditions: [
              {
                module_type: "diabetes",
                profile: { diabetes_type: "type_2" },
                latest_hba1c: { value_percent: 7.2 },
              },
              { module_type: "cancer", profile: null },
            ],
            open_follow_ups: [
              { title: "Foot exam", status: "status_unknown", due_at: "2026-11-30T09:00:00Z" },
            ],
          },
          citations: [],
          created_at: "2026-12-01T10:00:00Z",
        }}
      />,
    );

    const allergies = screen.getByRole("list", { name: "Allergies" });
    expect(allergies).toHaveTextContent("Latex · Rash · mild");
    expect(allergies).toHaveTextContent("Self-Reported");
    expect(screen.getByText("None in the records you can see.")).toBeInTheDocument();
    const conditions = screen.getByRole("list", { name: "Conditions" });
    expect(conditions).toHaveTextContent("Diabetes: Type 2 · Latest HbA1c 7.2%");
    expect(conditions).toHaveTextContent("Oncology");
    expect(screen.getByRole("list", { name: "Open follow-ups" })).toHaveTextContent(
      "Foot exam · due 2026-11-30 · status unknown, needs confirmation",
    );
    expect(screen.getByRole("button", { name: "Approve Draft" })).toBeInTheDocument();
  });
});
