import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  PharmacyWorkspace,
  SYNTHETIC_RX,
  buildSyntheticPrescription,
  createLivePharmacyApi,
  createMockPharmacyApi,
} from "@/features/pharmacy-workspace";

const NOW = new Date("2026-12-02T09:00:00Z");

function mockApi(options: Parameters<typeof createMockPharmacyApi>[0] = {}) {
  return createMockPharmacyApi({ now: () => NOW, ...options });
}

async function verify(id: string = SYNTHETIC_RX.prescriptionId, code: string = SYNTHETIC_RX.code) {
  const form = screen.getByRole("form", { name: "Verify a prescription" });
  fireEvent.change(within(form).getByLabelText("Prescription number"), { target: { value: id } });
  fireEvent.change(within(form).getByLabelText("Verification code"), { target: { value: code } });
  fireEvent.click(within(form).getByRole("button", { name: "Verify prescription" }));
}

function line(name: string) {
  return screen.getByRole("listitem", { name });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("<PharmacyWorkspace /> verification", () => {
  it("gives the same answer for a wrong code and an unknown prescription", async () => {
    render(<PharmacyWorkspace api={mockApi()} now={() => NOW} />);

    await verify(SYNTHETIC_RX.prescriptionId, "WRONG-CODE");
    const wrongCode = await screen.findByText(/could not be verified/);
    const message = wrongCode.textContent;

    await verify("00000000-0000-4000-8000-0000000fffff", SYNTHETIC_RX.code);
    expect((await screen.findByText(/could not be verified/)).textContent).toBe(message);
  });

  it("shows only prescription lines, initials and a substance-level allergy alert", async () => {
    render(<PharmacyWorkspace api={mockApi()} now={() => NOW} />);
    await verify();

    expect(await screen.findByText("Prescription for S. S.")).toBeInTheDocument();
    expect(screen.getByText("Recorded allergy")).toBeInTheDocument();
    expect(screen.getByText(/Patient history, diagnoses and documents are not available/)).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Prescription lines" }).children).toHaveLength(2);
  });
});

describe("<PharmacyWorkspace /> dispensing", () => {
  it("records a partial dispense and updates the remaining quantity", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "recordDispense");
    render(<PharmacyWorkspace api={api} now={() => NOW} />);
    await verify();

    const metformin = await screen.findByRole("listitem", { name: "Metformin (synthetic)" });
    fireEvent.change(within(metformin).getByLabelText("Quantity to dispense"), { target: { value: "30" } });
    fireEvent.click(within(metformin).getByRole("button", { name: "Dispense" }));

    expect(await within(line("Metformin (synthetic)")).findByText("Dispensed 30. 60 remaining.")).toBeInTheDocument();
    expect(within(line("Metformin (synthetic)")).getByText("60")).toBeInTheDocument();
    expect(within(line("Metformin (synthetic)")).getByText("Partially dispensed")).toBeInTheDocument();
    expect(screen.getAllByText("Partially dispensed").length).toBeGreaterThanOrEqual(2); // line + prescription
    expect(spy.mock.calls[0][1]).toMatchObject({
      line_id: "00000000-0000-4000-8000-00000000f101",
      dispensed_quantity: 30,
      idempotency_key: expect.any(String),
    });

    const log = await screen.findByRole("table", { name: "Dispense log" });
    expect(within(log).getByText("Metformin (synthetic) 850 mg")).toBeInTheDocument();
  });

  it("marks a line dispensed on full dispense and closes the prescription when all lines are done", async () => {
    render(<PharmacyWorkspace api={mockApi()} now={() => NOW} />);
    await verify();

    const amlodipine = await screen.findByRole("listitem", { name: "Amlodipine (synthetic)" });
    fireEvent.click(within(amlodipine).getByRole("button", { name: "Dispense all remaining (30)" }));
    expect(
      await within(line("Amlodipine (synthetic)")).findByText("Dispensed 30. Line fully dispensed."),
    ).toBeInTheDocument();
    expect(within(line("Amlodipine (synthetic)")).getByText("Dispensed")).toBeInTheDocument();
    expect(within(line("Amlodipine (synthetic)")).queryByRole("button")).not.toBeInTheDocument();

    fireEvent.click(within(line("Metformin (synthetic)")).getByRole("button", { name: "Dispense all remaining (90)" }));
    expect(await screen.findByText("Fully dispensed")).toBeInTheDocument();
  });

  it("blocks over-dispensing before calling the server", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "recordDispense");
    render(<PharmacyWorkspace api={api} now={() => NOW} />);
    await verify();

    const amlodipine = await screen.findByRole("listitem", { name: "Amlodipine (synthetic)" });
    fireEvent.change(within(amlodipine).getByLabelText("Quantity to dispense"), { target: { value: "31" } });
    fireEvent.click(within(amlodipine).getByRole("button", { name: "Dispense" }));

    expect(await within(amlodipine).findByText("Only 30 remain on this line.")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });

  it("refuses to dispense an expired prescription", async () => {
    const expired = buildSyntheticPrescription(NOW);
    expired.valid_until = new Date(NOW.getTime() - 60_000).toISOString();
    render(<PharmacyWorkspace api={mockApi({ prescription: expired })} now={() => NOW} />);
    await verify();

    expect(await screen.findByText("Prescription expired")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Dispense" })).not.toBeInTheDocument();
  });
});

describe("<PharmacyWorkspace /> review flags", () => {
  it("sends a non-blocking review request to the prescriber", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "createReviewFlag");
    render(<PharmacyWorkspace api={api} now={() => NOW} />);
    await verify();

    const form = await screen.findByRole("form", { name: "Ask the prescriber to review" });
    fireEvent.click(within(form).getByRole("button", { name: "Send review request" }));
    expect(await within(form).findByText(/at least 10 characters/)).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();

    fireEvent.change(within(form).getByLabelText("What should be reviewed?"), {
      target: { value: "Synthetic: same molecule already dispensed last week?" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Send review request" }));
    expect(await within(form).findByText("Sent to the prescriber for review.")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith(SYNTHETIC_RX.prescriptionId, {
      flag_type: "dose_clarification_needed",
      explanation: "Synthetic: same molecule already dispensed last week?",
    });
  });
});

describe("live pharmacy adapter — least privilege", () => {
  it("only ever reaches prescription, dispensing and pharmacy-log endpoints", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async () => new Response("{}", { status: 200, headers: { "Content-Type": "application/json" } }));
    const api = createLivePharmacyApi({ accessToken: "tok", activeRole: "pharmacist", organizationId: "org" });

    await api.verifyPrescription({ prescription_id: SYNTHETIC_RX.prescriptionId, verification_code: "X" });
    await api.recordDispense(SYNTHETIC_RX.prescriptionId, { line_id: "l", dispensed_quantity: 1, idempotency_key: "k" });
    await api.createReviewFlag(SYNTHETIC_RX.prescriptionId, { flag_type: "other", explanation: "Synthetic" });
    await api.getDispenseHistory();

    const urls = fetchMock.mock.calls.map(([url]) => String(url));
    expect(urls).toHaveLength(4);
    for (const url of urls) {
      expect(url).not.toMatch(/\/patients\/|\/documents|\/timeline|\/condition-cases/);
      expect(url).toMatch(/\/pharmacy\/|\/prescriptions\/|\/workspaces\/pharmacy\//);
    }
    const headers = fetchMock.mock.calls[0][1]?.headers as Headers;
    expect(headers.get("X-Active-Role")).toBe("pharmacist");
  });
});
