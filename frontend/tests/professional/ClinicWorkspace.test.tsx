import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMockCoordinationApi } from "@/features/care-coordination";
import {
  ClinicWorkspace,
  SYNTHETIC_CLINIC,
  createLiveClinicApi,
  createMockClinicApi,
} from "@/features/clinic-workspace";

const NOW = new Date("2026-12-02T09:00:00Z");
const ORG = SYNTHETIC_CLINIC.organizationId;

function setup() {
  const api = createMockClinicApi({ now: () => NOW, claimCode: "CLAIM-TEST-0042" });
  const coordinationApi = createMockCoordinationApi({ viewer: "clinician", tasks: [], now: () => NOW });
  render(<ClinicWorkspace api={api} coordinationApi={coordinationApi} organizationId={ORG} now={() => NOW} />);
  return { api, coordinationApi };
}

async function registerLeila() {
  const form = screen.getByRole("form", { name: "Register a provisional patient" });
  fireEvent.change(within(form).getByLabelText("First name"), { target: { value: "Leila" } });
  fireEvent.change(within(form).getByLabelText("Last name"), { target: { value: "Synthetic" } });
  fireEvent.change(within(form).getByLabelText("Date of birth"), { target: { value: "1979-06-15" } });
  fireEvent.click(within(form).getByRole("button", { name: "Register patient" }));
  await screen.findByLabelText("Claim code");
}

describe("<ClinicWorkspace />", () => {
  it("asks for a clinic context before anything else", () => {
    render(
      <ClinicWorkspace
        api={createMockClinicApi()}
        coordinationApi={createMockCoordinationApi({ viewer: "clinician", tasks: [] })}
        organizationId={null}
      />,
    );
    expect(screen.getByText("No clinic selected")).toBeInTheDocument();
  });

  it("validates and registers a provisional patient, showing the claim code once", async () => {
    const { api } = setup();
    const spy = vi.spyOn(api, "registerProvisionalPatient");
    const form = screen.getByRole("form", { name: "Register a provisional patient" });

    fireEvent.change(within(form).getByLabelText("Date of birth"), { target: { value: "2030-01-01" } });
    fireEvent.click(within(form).getByRole("button", { name: "Register patient" }));
    expect(await screen.findByText("Enter the first name.")).toBeInTheDocument();
    expect(screen.getByText("The date of birth cannot be in the future.")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();

    await registerLeila();
    expect(screen.getByLabelText("Claim code")).toHaveTextContent("CLAIM-TEST-0042");
    expect(screen.getByText("It is shown only once and works only once.")).toBeInTheDocument();
    expect(spy.mock.calls[0][0]).toEqual({
      first_name: "Leila",
      last_name: "Synthetic",
      date_of_birth: "1979-06-15",
      sex_at_birth: "unknown",
      preferred_language: "ar",
      emergency_contact_name: null,
      emergency_contact_phone: null,
      initial_clinician_user_id: null,
    });
    expect(screen.getByText("Selected: Leila Synthetic (provisional)")).toBeInTheDocument();
  });

  it("assigns a care team with a specialty preset the staff can narrow", async () => {
    const { api } = setup();
    const spy = vi.spyOn(api, "assignCareTeam");
    await registerLeila();

    const form = screen.getByRole("form", { name: "Assign a care team member" });
    fireEvent.change(within(form).getByLabelText("Role for this patient"), { target: { value: "endocrinologist" } });
    expect(within(form).getByLabelText("Diabetes record")).toBeChecked();
    expect(within(form).getByLabelText("Oncology record")).not.toBeChecked();
    fireEvent.click(within(form).getByLabelText("Documents"));

    fireEvent.click(within(form).getByRole("button", { name: "Add to care team" }));
    expect(await within(form).findByText("Choose a clinician.")).toBeInTheDocument();

    fireEvent.change(await within(form).findByLabelText("Clinician"), {
      target: { value: SYNTHETIC_CLINIC.clinicians[1].user_id },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Add to care team" }));
    expect(
      await within(form).findByText("Dr Karim Synthetic (Endocrinology) added to the care team."),
    ).toBeInTheDocument();
    const [, body] = spy.mock.calls[0];
    expect(body.organization_id).toBe(ORG);
    expect(body.relationship_role).toBe("endocrinologist");
    expect(body.allowed_categories).toContain("diabetes");
    expect(body.allowed_categories).not.toContain("documents");
    expect(body.allowed_categories).not.toContain("cancer");
  });

  it("books a future appointment and lists it as upcoming", async () => {
    const { coordinationApi } = setup();
    const spy = vi.spyOn(coordinationApi, "createAppointment");
    await registerLeila();

    const form = screen.getByRole("form", { name: "Schedule an appointment" });
    fireEvent.change(within(form).getByLabelText("Date and time"), { target: { value: "2026-11-30T10:00" } });
    fireEvent.click(within(form).getByRole("button", { name: "Book appointment" }));
    expect(await within(form).findByText(/must be in the future/)).toBeInTheDocument();
    expect(within(form).getByText(/need a location/)).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();

    fireEvent.change(within(form).getByLabelText("Date and time"), { target: { value: "2026-12-09T10:00" } });
    fireEvent.change(within(form).getByLabelText("Location"), { target: { value: "Synthetic Clinic Beja, room 1" } });
    fireEvent.change(within(form).getByLabelText("Clinician"), {
      target: { value: SYNTHETIC_CLINIC.clinicians[0].user_id },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Book appointment" }));

    expect(await within(form).findByText(/Appointment booked for/)).toBeInTheDocument();
    const upcoming = await screen.findByRole("list", { name: "Upcoming appointments" });
    expect(within(upcoming).getByText(/Dr Amel Synthetic \(GP\)/)).toBeInTheDocument();
    expect(spy.mock.calls[0][1]).toMatchObject({
      start_at: expect.stringMatching(/^2026-12-09T\d{2}:00:00\.000Z$/),
      duration_minutes: 30,
      channel: "in_person",
      location: "Synthetic Clinic Beja, room 1",
      clinician_user_id: SYNTHETIC_CLINIC.clinicians[0].user_id,
    });
  });

  it("rejects a malformed pasted patient identifier", () => {
    setup();
    fireEvent.change(screen.getByLabelText("Patient identifier"), { target: { value: "not-an-id" } });
    fireEvent.click(screen.getByRole("button", { name: "Use this patient" }));
    expect(screen.getByText("Paste the full patient identifier (36 characters).")).toBeInTheDocument();
  });
});

describe("registration with a primary clinician", () => {
  it("sends the chosen clinician as initial_clinician_user_id", async () => {
    const { api } = setup();
    const spy = vi.spyOn(api, "registerProvisionalPatient");
    const form = screen.getByRole("form", { name: "Register a provisional patient" });
    fireEvent.change(await within(form).findByLabelText("Primary clinician (optional)"), {
      target: { value: SYNTHETIC_CLINIC.clinicians[0].user_id },
    });
    await registerLeila();
    expect(spy.mock.calls[0][0].initial_clinician_user_id).toBe(SYNTHETIC_CLINIC.clinicians[0].user_id);
  });
});

describe("live clinic adapter — Member 2 patient_core contract", () => {
  afterEach(() => vi.restoreAllMocks());

  function respond(body: unknown, status = 201) {
    return vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
  }

  const request = {
    first_name: "Leila",
    last_name: "Synthetic",
    date_of_birth: "1979-06-15",
    sex_at_birth: "unknown" as const,
    preferred_language: "ar" as const,
    initial_clinician_user_id: null,
  };

  it("maps the nested PatientCreateResponseDTO to the clinic view", async () => {
    const fetchMock = respond({
      patient: {
        id: "00000000-0000-4000-8000-00000000abcd",
        user_id: null,
        profile_status: "provisional",
        created_by_org_id: ORG,
        created_at: "2026-12-02T09:00:00Z",
        updated_at: "2026-12-02T09:00:00Z",
      },
      profile: { first_name: "Leila", last_name: "Synthetic" },
      identifiers: [],
      claim_code: "kq3V_synthetic-token-from-token_urlsafe-32bytes",
    });
    const api = createLiveClinicApi({ accessToken: "t", activeRole: "clinic_staff", organizationId: ORG });

    await expect(api.registerProvisionalPatient(request)).resolves.toEqual({
      patient_id: "00000000-0000-4000-8000-00000000abcd",
      profile_status: "provisional",
      claim_code: "kq3V_synthetic-token-from-token_urlsafe-32bytes",
    });
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toMatch(/\/patients$/);
    expect(JSON.parse(String(init?.body))).not.toHaveProperty("profile_status");
  });

  it("refuses a non-provisional result instead of showing a missing claim code", async () => {
    respond({
      patient: { id: "x", user_id: "u", profile_status: "active", created_by_org_id: null, created_at: "", updated_at: "" },
      profile: { first_name: "A", last_name: "B" },
      identifiers: [],
      claim_code: null,
    });
    const api = createLiveClinicApi({ accessToken: "t", activeRole: "patient" });
    await expect(api.registerProvisionalPatient(request)).rejects.toMatchObject({
      code: "UNEXPECTED_PROFILE_STATUS",
    });
  });
});
