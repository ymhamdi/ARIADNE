import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { createMockCoordinationApi } from "@/features/care-coordination";
import {
  ClinicalNoteEditor,
  DoctorPatientWorkspace,
  PatientBrief,
  PatientRoster,
  PrescriptionBuilder,
  SYNTHETIC_DOCTOR_IDS,
  createLiveDoctorWorkspaceApi,
  createMockDoctorWorkspaceApi,
} from "@/features/doctor-workspace";
import { buildSyntheticBriefs } from "@/features/doctor-workspace/mocks";
import { WaselCareApiError } from "@/lib/api-client/client";

const NOW = new Date("2026-12-02T09:00:00Z");
const { patientA, patientB } = SYNTHETIC_DOCTOR_IDS;

function doctorApi() {
  return createMockDoctorWorkspaceApi({ now: () => NOW, verificationCode: "WC-TEST-0001" });
}

function fillLine(index: number, values: Record<string, string>) {
  const line = screen.getByRole("group", { name: `Line ${index}` });
  for (const [label, value] of Object.entries(values)) {
    fireEvent.change(within(line).getByLabelText(label), { target: { value } });
  }
}

describe("<PrescriptionBuilder />", () => {
  it("blocks submission until every line is complete and the prescriber signs", async () => {
    const api = doctorApi();
    const spy = vi.spyOn(api, "issuePrescription");
    render(<PrescriptionBuilder patientId={patientA} api={api} allergies={[]} now={() => NOW} />);

    fillLine(1, { Medicine: "Metformin", Quantity: "0" });
    fireEvent.click(screen.getByRole("button", { name: "Sign and issue prescription" }));

    expect(await screen.findByText('Line 1: enter the dose (e.g. "500 mg").')).toBeInTheDocument();
    expect(screen.getByText("Line 1: enter how often it is taken.")).toBeInTheDocument();
    expect(screen.getByText("Line 1: quantity must be a whole number from 1 to 1000.")).toBeInTheDocument();
    expect(screen.getByText("Confirm that you are the prescriber and sign the prescription.")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });

  it("issues a multi-line prescription and shows the verification code once", async () => {
    const api = doctorApi();
    const spy = vi.spyOn(api, "issuePrescription");
    const onIssued = vi.fn();
    render(
      <PrescriptionBuilder patientId={patientA} api={api} allergies={[]} now={() => NOW} onIssued={onIssued} />,
    );

    fillLine(1, { Medicine: "Metformin", Dose: "850 mg", Frequency: "twice daily", Quantity: "60" });
    fireEvent.click(screen.getByRole("button", { name: "Add a medicine" }));
    fillLine(2, { Medicine: "Amlodipine", Dose: "5 mg", Frequency: "once daily", Quantity: "30" });
    fireEvent.click(screen.getByLabelText("I am the prescribing clinician and I sign this prescription."));
    fireEvent.click(screen.getByRole("button", { name: "Sign and issue prescription" }));

    expect(await screen.findByLabelText("Verification code")).toHaveTextContent("WC-TEST-0001");
    expect(screen.getByText(/shown only once/)).toBeInTheDocument();
    const issued = onIssued.mock.calls[0][0];
    expect(screen.getByLabelText("Prescription number")).toHaveTextContent(issued.id);
    expect(JSON.stringify(issued)).not.toContain("WC-TEST-0001");
    expect(screen.getByText("Metformin 850 mg · twice daily · qty 60")).toBeInTheDocument();
    const [patientId, body] = spy.mock.calls[0];
    expect(patientId).toBe(patientA);
    expect(body.lines).toEqual([
      {
        drug_name: "Metformin",
        dose_text: "850 mg",
        route: "oral",
        frequency: "twice daily",
        prescribed_quantity: 60,
        duration_text: null,
        instructions: null,
      },
      expect.objectContaining({ drug_name: "Amlodipine", prescribed_quantity: 30 }),
    ]);
    expect(body.valid_until).toMatch(/^2027-01-0[12]T\d{2}:59:59\.000Z$/);
  });

  it("lets the clinician copy the number and the code separately", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    render(<PrescriptionBuilder patientId={patientA} api={doctorApi()} allergies={[]} now={() => NOW} />);
    fillLine(1, { Medicine: "Metformin", Dose: "850 mg", Frequency: "twice daily", Quantity: "60" });
    fireEvent.click(screen.getByLabelText("I am the prescribing clinician and I sign this prescription."));
    fireEvent.click(screen.getByRole("button", { name: "Sign and issue prescription" }));

    fireEvent.click(await screen.findByRole("button", { name: "Copy code" }));
    expect(await screen.findByRole("button", { name: "Code copied" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Copy number" }));
    expect(await screen.findByRole("button", { name: "Number copied" })).toBeInTheDocument();
    expect(writeText.mock.calls).toEqual([
      ["WC-TEST-0001"],
      [screen.getByLabelText("Prescription number").textContent],
    ]);
    vi.unstubAllGlobals();
  });

  it("sends the signed-in prescriber's names, within Member 2's limits", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async () => new Response("{}", { status: 201 }));
    const api = createLiveDoctorWorkspaceApi(
      { accessToken: "tok", activeRole: "clinician", organizationId: "org" },
      { prescriberName: "Dr Amel Synthetic", organizationName: "S".repeat(200) },
    );
    const line = {
      drug_name: "Metformin",
      dose_text: "850 mg",
      route: "oral" as const,
      frequency: "twice daily",
      prescribed_quantity: 60,
    };
    await api.issuePrescription(patientA, { valid_until: NOW.toISOString(), lines: [line] });

    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toMatch(new RegExp(`/patients/${patientA}/prescriptions$`));
    expect(JSON.parse(String(init?.body))).toEqual({
      valid_until: NOW.toISOString(),
      prescriber_name: "Dr Amel Synthetic",
      organization_name: "S".repeat(160),
      lines: [line],
    });
    fetchMock.mockRestore();
  });

  it("reminds about a recorded allergy without blocking the clinician", async () => {
    const api = doctorApi();
    const spy = vi.spyOn(api, "issuePrescription");
    const allergies = buildSyntheticBriefs(NOW)[patientA].allergies;
    render(<PrescriptionBuilder patientId={patientA} api={api} allergies={allergies} now={() => NOW} />);

    fillLine(1, { Medicine: "Penicillin V", Dose: "500 mg", Frequency: "4x daily", Quantity: "20" });
    expect(screen.getByText("Recorded allergy — please review")).toBeInTheDocument();
    expect(screen.getByText(/not a clinical decision/)).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("I am the prescribing clinician and I sign this prescription."));
    fireEvent.click(screen.getByRole("button", { name: "Sign and issue prescription" }));
    expect(await screen.findByText("Prescription signed")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it("shows a server refusal and keeps the form", async () => {
    const api = doctorApi();
    vi.spyOn(api, "issuePrescription").mockRejectedValue(
      new WaselCareApiError(403, "ACCESS_DENIED_ROLE", "Role cannot prescribe."),
    );
    render(<PrescriptionBuilder patientId={patientA} api={api} allergies={[]} now={() => NOW} />);
    fillLine(1, { Medicine: "Metformin", Dose: "850 mg", Frequency: "twice daily", Quantity: "60" });
    fireEvent.click(screen.getByLabelText("I am the prescribing clinician and I sign this prescription."));
    fireEvent.click(screen.getByRole("button", { name: "Sign and issue prescription" }));

    expect(await screen.findByText(/Your active role cannot do this/)).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Prescription" })).toBeInTheDocument();
  });
});

describe("<ClinicalNoteEditor />", () => {
  it("refuses to sign without explicit confirmation, then signs and locks the note", async () => {
    const api = doctorApi();
    const encounterSpy = vi.spyOn(api, "createEncounter");
    const noteSpy = vi.spyOn(api, "createNote");
    render(<ClinicalNoteEditor patientId={patientA} api={api} now={() => NOW} />);

    fireEvent.change(screen.getByLabelText("Note"), {
      target: { value: "Synthetic follow-up: patient reports feeling well." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign note" }));
    expect(await screen.findByText(/Confirm that you reviewed the note/)).toBeInTheDocument();
    expect(noteSpy).not.toHaveBeenCalled();

    fireEvent.click(screen.getByLabelText(/I reviewed this note and sign it/));
    fireEvent.click(screen.getByRole("button", { name: "Sign note" }));

    expect(await screen.findByText("Note signed and locked")).toBeInTheDocument();
    expect(screen.queryByLabelText("Note")).not.toBeInTheDocument();
    expect(encounterSpy).toHaveBeenCalledWith(patientA, {
      encounter_type: "consultation",
      start_at: NOW.toISOString(),
    });
    expect(noteSpy.mock.calls[0][1]).toEqual({
      note_type: "consultation",
      body: "Synthetic follow-up: patient reports feeling well.",
      signature_status: "signed",
    });
  });
});

describe("<PatientBrief />", () => {
  it("names withheld sections and never renders them", () => {
    render(<PatientBrief brief={buildSyntheticBriefs(NOW)[patientB]} now={NOW} />);
    expect(screen.getByText("Not shared with you")).toBeInTheDocument();
    expect(screen.getByText(/Allergies, Care tasks, Appointments\./)).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Allergies" })).not.toBeInTheDocument();
    expect(screen.queryByText("Open care tasks")).not.toBeInTheDocument();
    expect(screen.getByText("Contains synthetic demo data")).toBeInTheDocument();
  });

  it("shows provenance, unknown follow-ups and the condition slot contract", () => {
    const slot = vi.fn(() => <div>Condition panel</div>);
    render(<PatientBrief brief={buildSyntheticBriefs(NOW)[patientA]} renderConditionSlot={slot} now={NOW} />);

    expect(screen.getByText("58 y · female · Beja")).toBeInTheDocument();
    const meds = screen.getByRole("list", { name: "Active medications" });
    expect(within(meds).getByText("AI Extracted — Review Needed")).toBeInTheDocument();
    expect(within(meds).getByText("Patient Confirmed")).toBeInTheDocument();
    const unknown = screen.getByRole("list", { name: "Follow-ups needing confirmation" });
    expect(within(unknown).getByText(/no outcome recorded yet/)).toBeInTheDocument();
    expect(slot).toHaveBeenCalledWith({
      patientId: patientA,
      caseId: SYNTHETIC_DOCTOR_IDS.diabetesCaseId,
      moduleType: "diabetes",
      viewerMode: "clinician",
      canEdit: true,
    });
  });
});

describe("<DoctorPatientWorkspace />", () => {
  it("explains a refused relationship instead of showing data", async () => {
    render(
      <DoctorPatientWorkspace
        patientId="00000000-0000-4000-8000-00000000dead"
        api={doctorApi()}
        coordinationApi={createMockCoordinationApi({ viewer: "clinician", now: () => NOW })}
      />,
    );
    expect(await screen.findByText(/no active care relationship or share grant/)).toBeInTheDocument();
  });

  it("does not offer care tasks when they are outside the clinician's scope", async () => {
    render(
      <DoctorPatientWorkspace
        patientId={patientB}
        api={doctorApi()}
        coordinationApi={createMockCoordinationApi({ viewer: "clinician", now: () => NOW })}
        initialTab="tasks"
      />,
    );
    expect(await screen.findByText("Care tasks are not shared with you")).toBeInTheDocument();
  });

  it("reloads the overview on return and keeps an unsigned note while other tabs are open", async () => {
    const api = doctorApi();
    const brief = buildSyntheticBriefs(NOW)[patientA];
    const getBrief = vi.spyOn(api, "getBrief").mockResolvedValueOnce({ ...brief, active_medications: [] });
    render(
      <DoctorPatientWorkspace
        patientId={patientA}
        api={api}
        coordinationApi={createMockCoordinationApi({ viewer: "clinician", now: () => NOW })}
        conditionRenderers={{}}
      />,
    );
    expect(await screen.findByText("No active medications recorded.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Consultation note" }));
    fireEvent.change(screen.getByLabelText("Note"), { target: { value: "Synthetic unsigned note" } });

    fireEvent.click(screen.getByRole("button", { name: "Overview" }));
    await waitFor(() => expect(screen.queryByText("No active medications recorded.")).not.toBeInTheDocument());
    expect(getBrief).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole("form", { name: "Clinical note" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Consultation note" }));
    expect(screen.getByLabelText("Note")).toHaveValue("Synthetic unsigned note");
  });
});

describe("<PatientRoster />", () => {
  it("lists linked patients with follow-ups to confirm and links to their brief", async () => {
    render(<PatientRoster api={doctorApi()} />);
    const roster = await screen.findByRole("list", { name: "Patient roster" });
    const salma = within(roster).getByRole("link", { name: "Salma Synthetic" });
    expect(salma).toHaveAttribute("href", `/doctor/patients/${patientA}`);
    expect(within(roster).getByText("1 follow-up to confirm")).toBeInTheDocument();
    expect(within(roster).getByText(/Shared by the patient/)).toBeInTheDocument();
  });
});
