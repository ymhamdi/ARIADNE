import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WaselCareApiError } from "@/lib/api-client/client";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import {
  buildSyntheticFacts,
  createMockDocumentVaultApi,
  DocumentReview,
  SYNTHETIC_DOCUMENT_IDS,
  type DocumentVaultApi,
} from "@/features/document-vault";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const DOC_ID = SYNTHETIC_DOCUMENT_IDS.dischargeSummary;

function mockApi() {
  return createMockDocumentVaultApi({ now: () => new Date("2026-12-01T10:00:00Z") });
}

async function renderReview(api: DocumentVaultApi = mockApi(), documentId: string = DOC_ID) {
  render(<DocumentReview patientId={PATIENT_ID} documentId={documentId} api={api} />);
  await screen.findByRole("heading", { level: 1 });
}

function card(name: string) {
  return screen.getByRole("article", { name });
}

function section(name: RegExp) {
  return screen.getByRole("heading", { name }).closest("section") as HTMLElement;
}

/** The "Reviewed" section only appears once the review response has arrived. */
async function reviewedSection() {
  const heading = await screen.findByRole("heading", { name: /^Reviewed/ });
  return heading.closest("section") as HTMLElement;
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("<DocumentReview /> — side-by-side source", () => {
  it("shows each AI-extracted item next to its quoted source", async () => {
    await renderReview();

    expect(screen.getByRole("heading", { level: 1, name: "Discharge summary (synthetic)" })).toBeInTheDocument();
    const med = card("Medication");
    expect(within(med).getByText("AI Extracted — Review Needed")).toBeInTheDocument();
    const read = within(med).getByRole("region", { name: "What was read" });
    expect(within(read).getByText("850 mg")).toBeInTheDocument();
    const source = within(med).getByRole("region", { name: "Source in the document" });
    expect(within(source).getByText("Page 2 · Discharge medications")).toBeInTheDocument();
    expect(within(source).getByText("“Metformin 850mg twice daily”")).toBeInTheDocument();
    expect(within(section(/To review/)).getAllByRole("article")).toHaveLength(4);
  });

  it("warns instead of quoting when no source text was recorded", async () => {
    const facts = buildSyntheticFacts();
    facts[0].source_reference = null;
    await renderReview(createMockDocumentVaultApi({ facts }));
    expect(within(card("Allergy")).getByText(/Do not confirm it without checking/)).toBeInTheDocument();
  });

  it("says so when nothing was extracted", async () => {
    await renderReview(mockApi(), SYNTHETIC_DOCUMENT_IDS.blurryPhoto);
    expect(screen.getByText("Nothing was extracted from this document.")).toBeInTheDocument();
  });
});

describe("<DocumentReview /> — confirm, correct, reject", () => {
  it("confirms an item and moves it to Reviewed as patient-confirmed", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "reviewFact");
    await renderReview(api);

    fireEvent.click(within(card("Allergy")).getByRole("button", { name: "Confirm" }));

    expect(within(await reviewedSection()).getByText("Patient Confirmed")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith("00000000-0000-4000-8000-00000000f001", { decision: "confirmed" });
    expect(within(card("Allergy")).queryByRole("button", { name: "Confirm" })).not.toBeInTheDocument();
    expect(within(card("Allergy")).queryByText("AI Extracted — Review Needed")).not.toBeInTheDocument();
  });

  it("sends a correction and shows it next to the original extraction", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "reviewFact");
    await renderReview(api);

    fireEvent.click(within(card("Medication")).getByRole("button", { name: "Edit & confirm" }));
    const form = screen.getByRole("form", { name: "Correct this item" });
    fireEvent.change(within(form).getByLabelText("Dose text"), { target: { value: "1000 mg" } });
    fireEvent.change(within(form).getByLabelText("Note (optional)"), { target: { value: "Dose changed at discharge" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save correction & confirm" }));

    const corrected = within(await reviewedSection()).getByRole("article", { name: "Medication" });
    expect(spy).toHaveBeenCalledWith("00000000-0000-4000-8000-00000000f002", {
      decision: "corrected",
      corrected_value_json: { drug_name: "Metformin", dose_text: "1000 mg", frequency: "twice daily" },
      comment: "Dose changed at discharge",
    });
    expect(within(corrected).getByText("Patient Confirmed")).toBeInTheDocument();
    // Non-destructive: the original reading stays visible above the correction.
    expect(within(within(corrected).getByLabelText("Extracted values")).getByText("850 mg")).toBeInTheDocument();
    expect(within(within(corrected).getByLabelText("Your correction")).getByText("1000 mg")).toBeInTheDocument();
  });

  it("keeps numbers as numbers when correcting a measurement", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "reviewFact");
    await renderReview(api, SYNTHETIC_DOCUMENT_IDS.labReport);

    fireEvent.click(within(card("Measurement")).getByRole("button", { name: "Edit & confirm" }));
    fireEvent.change(screen.getByLabelText("Value numeric"), { target: { value: "7.4" } });
    fireEvent.click(screen.getByRole("button", { name: "Save correction & confirm" }));

    within(await reviewedSection()).getByRole("article", { name: "Measurement" });
    expect(spy).toHaveBeenCalledWith("00000000-0000-4000-8000-00000000f005", {
      decision: "corrected",
      corrected_value_json: { label: "HbA1c", value_numeric: 7.4, unit: "%" },
    });
  });

  it("refuses an 'Edit & confirm' with no change", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "reviewFact");
    await renderReview(api);

    fireEvent.click(within(card("Allergy")).getByRole("button", { name: "Edit & confirm" }));
    fireEvent.click(screen.getByRole("button", { name: "Save correction & confirm" }));
    expect(await screen.findByText(/Change at least one value/)).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });

  it("asks for confirmation before rejecting, then marks the item rejected", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "reviewFact");
    await renderReview(api);

    fireEvent.click(within(card("Health condition")).getByRole("button", { name: "Reject" }));
    expect(spy).not.toHaveBeenCalled();
    const confirm = screen.getByRole("group", { name: "Confirm rejection" });
    fireEvent.click(within(confirm).getByRole("button", { name: "Yes, reject" }));

    expect(within(await reviewedSection()).getByText("Rejected")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith("00000000-0000-4000-8000-00000000f003", { decision: "rejected" });
  });

  it("keeps the item pending and explains the error if the review fails", async () => {
    const api = mockApi();
    vi.spyOn(api, "reviewFact").mockRejectedValue(
      new WaselCareApiError(400, "INVALID_STATE_TRANSITION", "Already reviewed"),
    );
    await renderReview(api);

    fireEvent.click(within(card("Allergy")).getByRole("button", { name: "Confirm" }));
    expect(await within(card("Allergy")).findByText(/Already reviewed:/)).toBeInTheDocument();
    expect(within(card("Allergy")).getByText("AI Extracted — Review Needed")).toBeInTheDocument();
    expect(within(section(/To review/)).getAllByRole("article")).toHaveLength(4);
  });
});

describe("<DocumentReview /> — original file (D7)", () => {
  it("opens the original from an authenticated blob in mock mode", async () => {
    const create = vi.fn(() => "blob:synthetic");
    const revoke = vi.fn();
    Object.assign(URL, { createObjectURL: create, revokeObjectURL: revoke });
    const api = mockApi();
    const openSpy = vi.spyOn(api, "openOriginal");
    await renderReview(api);

    fireEvent.click(screen.getByRole("button", { name: "Show original file" }));
    expect(await screen.findByTitle("Original document")).toHaveAttribute("src", "blob:synthetic");
    expect(openSpy).toHaveBeenCalledWith(DOC_ID);

    fireEvent.click(screen.getByRole("button", { name: "Hide original file" }));
    expect(revoke).toHaveBeenCalledWith("blob:synthetic");
  });

  it("does not offer the original file when the adapter cannot fetch it", async () => {
    const api = mockApi();
    await renderReview({ ...api, isMock: false, canOpenOriginal: false });
    expect(screen.queryByRole("button", { name: "Show original file" })).not.toBeInTheDocument();
    expect(screen.getByText(/not available yet/)).toBeInTheDocument();
  });
});
