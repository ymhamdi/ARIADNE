import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WaselCareApiError } from "@/lib/api-client/client";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import {
  buildSyntheticMedications,
  buildSyntheticPrescriptions,
  createMockMedicationsApi,
  dispenseProgress,
  PatientMedications,
  type MedicationsApi,
} from "@/features/patient-medications";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const NOW = new Date("2026-12-01T10:00:00Z");

function mockApi() {
  return createMockMedicationsApi({ now: () => NOW });
}

async function renderPage(api: MedicationsApi = mockApi()) {
  render(<PatientMedications patientId={PATIENT_ID} api={api} />);
  await screen.findByRole("list", { name: "Current medicines" });
}

/** A medicine in the current list (prescription cards can carry the same name). */
function medicine(name: string) {
  return within(screen.getByRole("list", { name: "Current medicines" })).getByRole("article", { name });
}

describe("<PatientMedications /> — medicines", () => {
  it("lists current medicines with a badge that says where each came from", async () => {
    await renderPage();
    const current = screen.getByRole("list", { name: "Current medicines" });
    expect(within(current).getAllByRole("article")).toHaveLength(5);

    const metformin = medicine("Metformin");
    expect(within(metformin).getByText("850 mg · Twice a day with meals · oral")).toBeInTheDocument();
    expect(within(metformin).getByText("Clinician Verified")).toBeInTheDocument();
    expect(within(metformin).getByText("From a prescription")).toBeInTheDocument();
    expect(within(metformin).getByText("Linked to a condition follow-up")).toBeInTheDocument();

    const paracetamol = medicine("Paracetamol");
    expect(within(paracetamol).getByText("Self-Reported")).toBeInTheDocument();
    expect(within(paracetamol).queryByText("Clinician Verified")).not.toBeInTheDocument();
    expect(within(paracetamol).getByText("Entered by you")).toBeInTheDocument();

    expect(within(medicine("Ferrous sulfate")).getByText("Patient Confirmed")).toBeInTheDocument();
  });

  it("keeps stopped medicines out of the current list", async () => {
    await renderPage();
    const current = screen.getByRole("list", { name: "Current medicines" });
    expect(within(current).queryByRole("article", { name: "Omeprazole" })).not.toBeInTheDocument();
    const past = screen.getByRole("list", { name: "Past medicines" });
    expect(within(within(past).getByRole("article", { name: "Omeprazole" })).getByText(/Stopped/)).toBeInTheDocument();
  });

  it("adds a medicine as self-reported and sends only the filled-in fields", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "addMedication");
    await renderPage(api);

    fireEvent.click(screen.getByRole("button", { name: "Add a medicine" }));
    const form = screen.getByRole("form", { name: "Add a medicine" });
    fireEvent.change(within(form).getByLabelText("Medicine name"), { target: { value: "  Vitamin D  " } });
    fireEvent.change(within(form).getByLabelText("Dose (optional)"), { target: { value: "1000 IU" } });
    fireEvent.click(within(form).getByRole("button", { name: "Add to my list" }));

    expect(await screen.findByText("Added to your list")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith(PATIENT_ID, { drug_name: "  Vitamin D  ", dose_text: "1000 IU", frequency: "", route: "" });
    const added = medicine("Vitamin D");
    expect(within(added).getByText("Self-Reported")).toBeInTheDocument();
    expect(within(added).queryByText("Clinician Verified")).not.toBeInTheDocument();
  });

  it("asks for a name before calling the server", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "addMedication");
    await renderPage(api);
    fireEvent.click(screen.getByRole("button", { name: "Add a medicine" }));
    fireEvent.submit(screen.getByRole("form", { name: "Add a medicine" }));
    expect(await screen.findByText("Enter the name of the medicine.")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });

  it("shows the server's error and keeps the form open when adding fails", async () => {
    const api = mockApi();
    vi.spyOn(api, "addMedication").mockRejectedValue(
      new WaselCareApiError(403, "ACCESS_DENIED_SCOPE", "Not allowed", {}, "req_m1"),
    );
    await renderPage(api);
    fireEvent.click(screen.getByRole("button", { name: "Add a medicine" }));
    fireEvent.change(screen.getByLabelText("Medicine name"), { target: { value: "Ibuprofen" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to my list" }));
    expect(await screen.findByText("Access restricted")).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Add a medicine" })).toBeInTheDocument();
  });
});

describe("<PatientMedications /> — prescriptions", () => {
  it("shows how much of each prescribed medicine has been dispensed", async () => {
    await renderPage();
    const current = screen.getByRole("list", { name: "Current prescriptions" });
    expect(within(current).getAllByRole("article")).toHaveLength(2);

    const oncology = within(current).getByRole("article", { name: /Ondansetron/ });
    expect(within(oncology).getByText("Partly collected")).toBeInTheDocument();
    expect(within(oncology).getByText("10 of 30 dispensed")).toBeInTheDocument();
    expect(within(oncology).getByText("2 of 2 dispensed")).toBeInTheDocument();
    expect(within(oncology).getByText("SYN-7350")).toBeInTheDocument();

    const past = screen.getByRole("list", { name: "Past prescriptions" });
    expect(within(past).getByText("Fully collected")).toBeInTheDocument();
    expect(within(past).getByText("Expired")).toBeInTheDocument();
  });

  it("never invents a pharmacy code when the server does not send one", async () => {
    const rx = buildSyntheticPrescriptions(NOW).map((p) => ({ ...p, verification_code: undefined }));
    await renderPage(createMockMedicationsApi({ prescriptions: rx, now: () => NOW }));
    expect(screen.queryByText(/SYN-/)).not.toBeInTheDocument();
    expect(screen.getAllByText(/Ask the clinician who prescribed it/)).toHaveLength(2);
  });

  it("still shows prescriptions when the medicines list fails, and retries it", async () => {
    const api = mockApi();
    vi.spyOn(api, "listMedications")
      .mockRejectedValueOnce(new WaselCareApiError(500, "HTTP_ERROR", "Boom", {}, "req_m2"))
      .mockResolvedValueOnce(buildSyntheticMedications(NOW));
    render(<PatientMedications patientId={PATIENT_ID} api={api} />);

    expect(await screen.findByText(/Reference: req_m2/)).toBeInTheDocument();
    expect(await screen.findByRole("list", { name: "Current prescriptions" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("list", { name: "Current medicines" })).toBeInTheDocument();
  });
});

describe("<PatientMedications /> — states", () => {
  it("shows loading, then empty states", async () => {
    render(
      <PatientMedications
        patientId={PATIENT_ID}
        api={createMockMedicationsApi({ medications: [], prescriptions: [], now: () => NOW })}
      />,
    );
    expect(screen.getAllByRole("status")[0]).toHaveTextContent(/Loading your/);
    expect(await screen.findByText("No current medicines are recorded.")).toBeInTheDocument();
    expect(await screen.findByText("You have no prescriptions yet.")).toBeInTheDocument();
  });

  it("labels mock data, and does not for a live adapter", async () => {
    const { unmount } = render(<PatientMedications patientId={PATIENT_ID} api={mockApi()} />);
    expect(await screen.findByText("Synthetic demo data")).toBeInTheDocument();
    unmount();
    const live: MedicationsApi = {
      isMock: false,
      listMedications: async () => [],
      addMedication: async () => {
        throw new Error("unused");
      },
      listPrescriptions: async () => [],
    };
    render(<PatientMedications patientId={PATIENT_ID} api={live} />);
    await screen.findByText("No current medicines are recorded.");
    expect(screen.queryByText("Synthetic demo data")).not.toBeInTheDocument();
  });
});

describe("dispenseProgress", () => {
  it("never reports more than was prescribed", () => {
    expect(dispenseProgress({ prescribed_quantity: 90, dispensed_quantity_total: 30 })).toEqual({
      dispensed: 30,
      prescribed: 90,
      remaining: 60,
      percent: 33,
    });
    expect(dispenseProgress({ prescribed_quantity: 10, dispensed_quantity_total: 12 }).percent).toBe(100);
    expect(dispenseProgress({ prescribed_quantity: 0, dispensed_quantity_total: 0 }).percent).toBe(0);
  });
});
