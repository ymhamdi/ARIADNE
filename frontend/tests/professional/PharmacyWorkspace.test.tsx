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
import { WaselCareApiError } from "@/lib/api-client/client";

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

  it("sends the code with its letter case untouched and without the spaces of a wrapped copy", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "verifyPrescription");
    render(<PharmacyWorkspace api={api} now={() => NOW} />);

    await verify(SYNTHETIC_RX.prescriptionId, SYNTHETIC_RX.code.toUpperCase());
    expect(await screen.findByText(/could not be verified/)).toBeInTheDocument();

    await verify(SYNTHETIC_RX.prescriptionId, ` ${SYNTHETIC_RX.code.slice(0, 20)}\t${SYNTHETIC_RX.code.slice(20)} `);
    expect(await screen.findByText("Prescription for S. S.")).toBeInTheDocument();
    expect(spy).toHaveBeenLastCalledWith({
      prescription_id: SYNTHETIC_RX.prescriptionId,
      verification_code: SYNTHETIC_RX.code,
    });
  });

  it("says why a cancelled or expired prescription cannot be opened", async () => {
    const cancelled = { ...buildSyntheticPrescription(NOW), status: "cancelled" as const };
    const { unmount } = render(<PharmacyWorkspace api={mockApi({ prescription: cancelled })} now={() => NOW} />);
    await verify();
    expect(await screen.findByText(/Prescription is cancelled.*contact the prescriber/)).toBeInTheDocument();
    unmount();

    const old = { ...buildSyntheticPrescription(NOW), valid_until: NOW.toISOString() };
    render(<PharmacyWorkspace api={mockApi({ prescription: old })} now={() => NOW} />);
    await verify();
    expect(await screen.findByText(/Prescription has expired/)).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Prescription lines" })).not.toBeInTheDocument();
  });

  it("copes with everything Member 2's schema may leave empty", async () => {
    const full = buildSyntheticPrescription(NOW);
    const sparse = {
      ...full,
      valid_until: null,
      prescriber_name: null,
      organization_name: null,
      patient_initials: null,
      severe_drug_allergy_warnings: [],
      lines: [{ ...full.lines[0], route: null, frequency: null, duration_text: null, instructions: null }],
    };
    render(<PharmacyWorkspace api={mockApi({ prescription: sparse })} now={() => NOW} />);
    await verify();

    expect(await screen.findByText("Prescriber not named · no end date")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Dispense all remaining (90)" })).toBeEnabled();
    expect(screen.queryByText("Recorded severe allergy")).not.toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/null|undefined|Invalid Date/);
  });

  it("shows only prescription lines, initials and a substance-level allergy alert", async () => {
    render(<PharmacyWorkspace api={mockApi()} now={() => NOW} />);
    await verify();

    expect(await screen.findByText("Prescription for S. S.")).toBeInTheDocument();
    expect(screen.getByText("Recorded severe allergy")).toBeInTheDocument();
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
    expect(spy).toHaveBeenCalledWith(SYNTHETIC_RX.prescriptionId, {
      verification_code: SYNTHETIC_RX.code,
      prescription_line_id: "00000000-0000-4000-8000-00000000f101",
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
    // No dispense control is left. (The receipt seal is a button too, but it dispenses nothing.)
    expect(within(line("Amlodipine (synthetic)")).queryByRole("button", { name: /dispense/i })).not.toBeInTheDocument();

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

  it("stops dispensing when the prescription expires while it is on screen", async () => {
    const closing = buildSyntheticPrescription(NOW);
    closing.valid_until = new Date(NOW.getTime() + 60_000).toISOString();
    const later = new Date(NOW.getTime() + 120_000);
    render(<PharmacyWorkspace api={mockApi({ prescription: closing })} now={() => later} />);
    await verify();

    expect(await screen.findByText("Prescription expired")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Dispense" })).not.toBeInTheDocument();
  });

  it("retries a dispense whose answer was lost with the same key, so it counts once", async () => {
    const api = mockApi();
    const record = api.recordDispense.bind(api);
    const spy = vi.spyOn(api, "recordDispense").mockImplementationOnce(async (id, body) => {
      await record(id, body); // Recorded by the server…
      throw new TypeError("Failed to fetch"); // …but the answer never arrives.
    });
    render(<PharmacyWorkspace api={api} now={() => NOW} />);
    await verify();

    const metformin = await screen.findByRole("listitem", { name: "Metformin (synthetic)" });
    fireEvent.change(within(metformin).getByLabelText("Quantity to dispense"), { target: { value: "30" } });
    fireEvent.click(within(metformin).getByRole("button", { name: "Dispense" }));

    expect(await within(metformin).findByText(/did not confirm this dispense of 30/)).toBeInTheDocument();
    // Until it is settled, no other quantity can be sent for this line.
    expect(within(metformin).queryByLabelText("Quantity to dispense")).not.toBeInTheDocument();
    fireEvent.click(within(metformin).getByRole("button", { name: "Check this dispense of 30 again" }));

    expect(await within(metformin).findByText(/30 was already recorded/)).toBeInTheDocument();
    expect(within(metformin).getByText("60")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledTimes(2);
    expect(spy.mock.calls[1]).toEqual(spy.mock.calls[0]);
  });

  it("reloads the quantities when another pharmacy dispensed in the meantime", async () => {
    const api = mockApi();
    render(<PharmacyWorkspace api={api} now={() => NOW} />);
    await verify();
    const amlodipine = await screen.findByRole("listitem", { name: "Amlodipine (synthetic)" });
    await api.recordDispense(SYNTHETIC_RX.prescriptionId, {
      verification_code: SYNTHETIC_RX.code,
      prescription_line_id: "00000000-0000-4000-8000-00000000f102",
      dispensed_quantity: 20,
      idempotency_key: "other-pharmacy",
    });

    fireEvent.click(within(amlodipine).getByRole("button", { name: "Dispense all remaining (30)" }));
    expect(await within(amlodipine).findByText(/Nothing was recorded/)).toBeInTheDocument();
    expect(within(amlodipine).getByRole("button", { name: "Dispense all remaining (10)" })).toBeEnabled();
  });

  it("keeps both results when two lines are dispensed at the same time", async () => {
    render(<PharmacyWorkspace api={mockApi()} now={() => NOW} />);
    await verify();
    await screen.findByRole("list", { name: "Prescription lines" });

    fireEvent.click(within(line("Metformin (synthetic)")).getByRole("button", { name: /Dispense all/ }));
    fireEvent.click(within(line("Amlodipine (synthetic)")).getByRole("button", { name: /Dispense all/ }));
    expect(await screen.findByText("Fully dispensed")).toBeInTheDocument();
  });

  it("never stores the verification code and forgets it with the prescription", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const api = mockApi();
    render(<PharmacyWorkspace api={api} now={() => NOW} />);
    await verify();

    fireEvent.click(await screen.findByRole("button", { name: "Verify another prescription" }));
    expect(screen.getByLabelText("Verification code")).toHaveValue("");
    expect(document.body.innerHTML).not.toContain(SYNTHETIC_RX.code);
    // The trust-ledger may store signed receipts (no code inside); the code itself must never be stored.
    for (const [key, value] of setItem.mock.calls) {
      expect(`${key} ${value}`).not.toContain(SYNTHETIC_RX.code);
    }
  });

  it("shows a refusal as final instead of offering to check again", async () => {
    const api = mockApi();
    vi.spyOn(api, "recordDispense").mockRejectedValue(
      new WaselCareApiError(400, "INVALID_STATE_TRANSITION", "Prescription has expired"),
    );
    render(<PharmacyWorkspace api={api} now={() => NOW} />);
    await verify();

    const metformin = await screen.findByRole("listitem", { name: "Metformin (synthetic)" });
    fireEvent.click(within(metformin).getByRole("button", { name: /Dispense all/ }));
    expect(await within(metformin).findByText("Prescription has expired")).toBeInTheDocument();
    expect(within(metformin).queryByRole("button", { name: /again/ })).not.toBeInTheDocument();
  });
});

describe("<PharmacyWorkspace /> dispense log", () => {
  it("never shows the backend's stand-in log next to real dispenses", async () => {
    render(<PharmacyWorkspace api={{ ...mockApi(), isMock: false }} now={() => NOW} />);
    expect(await screen.findByText(/The log is not connected yet/)).toBeInTheDocument();
    expect(screen.queryByText("No dispenses recorded yet.")).not.toBeInTheDocument();
  });
});

describe("<PharmacyWorkspace /> review flags", () => {
  it("sends a non-blocking review request to the prescriber", async () => {
    const createReviewFlag = vi.fn(mockApi().createReviewFlag!);
    const api = { ...mockApi(), createReviewFlag };
    render(<PharmacyWorkspace api={api} now={() => NOW} />);
    await verify();

    const form = await screen.findByRole("form", { name: "Ask the prescriber to review" });
    fireEvent.click(within(form).getByRole("button", { name: "Send review request" }));
    expect(await within(form).findByText(/at least 10 characters/)).toBeInTheDocument();
    expect(createReviewFlag).not.toHaveBeenCalled();

    fireEvent.change(within(form).getByLabelText("What should be reviewed?"), {
      target: { value: "Synthetic: same molecule already dispensed last week?" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Send review request" }));
    expect(await within(form).findByText("Sent to the prescriber for review.")).toBeInTheDocument();
    expect(createReviewFlag).toHaveBeenCalledWith(SYNTHETIC_RX.prescriptionId, {
      flag_type: "dose_clarification_needed",
      explanation: "Synthetic: same molecule already dispensed last week?",
    });
  });

  it("says so, without a form, while the backend has no endpoint for it", async () => {
    render(<PharmacyWorkspace api={{ ...mockApi(), createReviewFlag: null }} now={() => NOW} />);
    await verify();

    expect(await screen.findByText(/not available yet/)).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "Ask the prescriber to review" })).not.toBeInTheDocument();
  });
});

describe("live pharmacy adapter — least privilege", () => {
  it("only ever reaches prescription, dispensing and pharmacy-log endpoints", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async () => new Response("{}", { status: 200, headers: { "Content-Type": "application/json" } }));
    const api = createLivePharmacyApi({ accessToken: "tok", activeRole: "pharmacist", organizationId: "org" });

    await api.verifyPrescription({ prescription_id: SYNTHETIC_RX.prescriptionId, verification_code: "X" });
    await api.recordDispense(SYNTHETIC_RX.prescriptionId, {
      verification_code: "X",
      prescription_line_id: "l",
      dispensed_quantity: 1,
      idempotency_key: "k",
    });
    await api.getDispenseHistory();
    expect(api.createReviewFlag).toBeNull();

    const urls = fetchMock.mock.calls.map(([url]) => String(url));
    expect(urls).toHaveLength(3);
    for (const url of urls) {
      expect(url).not.toMatch(/\/patients\/|\/documents|\/timeline|\/condition-cases/);
      expect(url).toMatch(/\/pharmacy\/|\/prescriptions\/|\/workspaces\/pharmacy\//);
    }
    const headers = fetchMock.mock.calls[0][1]?.headers as Headers;
    expect(headers.get("X-Active-Role")).toBe("pharmacist");
    expect(headers.get("X-Access-Purpose")).toBe("dispensing");
    expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).toEqual({
      verification_code: "X",
      prescription_line_id: "l",
      dispensed_quantity: 1,
      idempotency_key: "k",
    });
  });
});
