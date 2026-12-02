import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WaselCareApiError } from "@/lib/api-client/client";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import {
  createMockDocumentVaultApi,
  DocumentVault,
  SYNTHETIC_DOCUMENT_IDS,
  type DocumentVaultApi,
} from "@/features/document-vault";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const NOW = new Date("2026-12-01T10:00:00Z");

function mockApi() {
  return createMockDocumentVaultApi({ now: () => NOW });
}

function pdf(name = "letter.pdf", type = "application/pdf", size?: number): File {
  const file = new File(["%PDF-1.4 synthetic"], name, { type });
  if (size !== undefined) Object.defineProperty(file, "size", { value: size });
  return file;
}

async function renderVault(api: DocumentVaultApi = mockApi(), pollIntervalMs = 10) {
  render(<DocumentVault patientId={PATIENT_ID} api={api} pollIntervalMs={pollIntervalMs} />);
  await screen.findByRole("list", { name: "Your documents" });
}

function fillUpload(file: File | null, type = "discharge_summary", title = "") {
  const form = screen.getByRole("form", { name: "Upload a document" });
  if (file) fireEvent.change(within(form).getByLabelText("File"), { target: { files: [file] } });
  fireEvent.change(within(form).getByLabelText("Document type"), { target: { value: type } });
  if (title) fireEvent.change(within(form).getByLabelText("Title (optional)"), { target: { value: title } });
  fireEvent.click(within(form).getByRole("button", { name: "Upload document" }));
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("<DocumentVault /> — document list", () => {
  it("lists documents with their processing status and a review link when ready", async () => {
    await renderVault();

    const discharge = screen.getByRole("listitem", { name: "Discharge summary (synthetic)" });
    expect(within(discharge).getByText("Read — ready to review")).toBeInTheDocument();
    expect(within(discharge).getByRole("link", { name: "Review what was found" })).toHaveAttribute(
      "href",
      `/patient/documents/${SYNTHETIC_DOCUMENT_IDS.dischargeSummary}`,
    );
    expect(screen.getByText("Synthetic demo data")).toBeInTheDocument();
  });

  it("explains a document that could not be read reliably and offers no review", async () => {
    await renderVault();
    const photo = screen.getByRole("listitem", { name: "Photo of a letter (synthetic)" });
    expect(within(photo).getByText("Needs manual review")).toBeInTheDocument();
    expect(within(photo).getByText(/nothing was extracted/)).toBeInTheDocument();
    expect(within(photo).queryByRole("link")).not.toBeInTheDocument();
  });

  it("shows an empty state when there are no documents", async () => {
    render(
      <DocumentVault patientId={PATIENT_ID} api={createMockDocumentVaultApi({ documents: [], facts: [] })} />,
    );
    expect(await screen.findByText("You have not uploaded any documents yet.")).toBeInTheDocument();
  });

  it("shows a load error with a working retry", async () => {
    const mock = mockApi();
    const listDocuments = vi
      .fn<DocumentVaultApi["listDocuments"]>()
      .mockRejectedValueOnce(new WaselCareApiError(503, "HTTP_ERROR", "Down", {}, "req_9"))
      .mockImplementation((id) => mock.listDocuments(id));
    render(<DocumentVault patientId={PATIENT_ID} api={{ ...mock, isMock: false, listDocuments }} />);

    expect(await screen.findByText(/Reference: req_9/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("list", { name: "Your documents" })).toBeInTheDocument();
  });
});

describe("<DocumentVault /> — upload and processing", () => {
  it("uploads, then polls until the document has been read", async () => {
    const api = mockApi();
    const uploadSpy = vi.spyOn(api, "uploadDocument");
    const listSpy = vi.spyOn(api, "listDocuments");
    await renderVault(api);

    const file = pdf();
    fillUpload(file, "lab_report", "Synthetic lab letter");

    expect(await screen.findByText("Upload received")).toBeInTheDocument();
    expect(uploadSpy).toHaveBeenCalledWith(PATIENT_ID, {
      file,
      document_type: "lab_report",
      title: "Synthetic lab letter",
      document_date: undefined,
    });

    const item = await screen.findByRole("listitem", { name: "Synthetic lab letter" });
    await waitFor(() => expect(within(item).getByText("Read — ready to review")).toBeInTheDocument());
    expect(within(item).getByRole("link", { name: "Review what was found" })).toBeInTheDocument();

    // Polling stops once nothing is queued or processing.
    const calls = listSpy.mock.calls.length;
    await new Promise((r) => setTimeout(r, 60));
    expect(listSpy.mock.calls.length).toBe(calls);
    expect(screen.queryByText("Checking for updates…")).not.toBeInTheDocument();
  });

  it("shows the in-progress status while a document is being read", async () => {
    const api = mockApi();
    await renderVault(api, 60_000);
    fillUpload(pdf(), "other", "Slow letter");
    const item = await screen.findByRole("listitem", { name: "Slow letter" });
    expect(within(item).getByText("Being read…")).toBeInTheDocument();
    expect(screen.getByText("Checking for updates…")).toBeInTheDocument();
  });

  it("asks for a file and a document type before calling the API", async () => {
    const api = mockApi();
    const uploadSpy = vi.spyOn(api, "uploadDocument");
    await renderVault(api);

    fillUpload(null);
    expect(await screen.findByText("Choose a file to upload.")).toBeInTheDocument();
    fillUpload(pdf(), "");
    expect(await screen.findByText("Choose the type of document.")).toBeInTheDocument();
    expect(uploadSpy).not.toHaveBeenCalled();
  });

  it("rejects unsupported and oversized files on the client", async () => {
    const api = mockApi();
    const uploadSpy = vi.spyOn(api, "uploadDocument");
    await renderVault(api);

    fillUpload(pdf("notes.txt", "text/plain"));
    expect(await screen.findByText("Only PDF, PNG or JPEG files can be uploaded.")).toBeInTheDocument();
    fillUpload(pdf("big.pdf", "application/pdf", 20 * 1024 * 1024 + 1));
    expect(await screen.findByText("This file is larger than 20 MB.")).toBeInTheDocument();
    expect(uploadSpy).not.toHaveBeenCalled();
  });

  it("explains server-side upload errors", async () => {
    const api = mockApi();
    vi.spyOn(api, "uploadDocument").mockRejectedValue(
      new WaselCareApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Nope"),
    );
    await renderVault(api);
    fillUpload(pdf());
    expect(await screen.findByText("File type not supported")).toBeInTheDocument();
  });

  it("stops polling after a failed refresh and lets the user check again", async () => {
    const api = mockApi();
    await renderVault(api);
    const real = api.listDocuments.bind(api);
    const listSpy = vi.spyOn(api, "listDocuments").mockRejectedValueOnce(new WaselCareApiError(503, "HTTP_ERROR", "Down"));

    fillUpload(pdf(), "other", "Retry letter");
    expect(await screen.findByText("Could not refresh processing status")).toBeInTheDocument();

    listSpy.mockImplementation(real);
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    const item = await screen.findByRole("listitem", { name: "Retry letter" });
    await waitFor(() => expect(within(item).getByText("Read — ready to review")).toBeInTheDocument());
  });
});
