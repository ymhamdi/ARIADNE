import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { createMockCoordinationApi } from "@/features/care-coordination";
import { ClinicWorkspace, SYNTHETIC_CLINIC, createMockClinicApi } from "@/features/clinic-workspace";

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
      profile_status: "provisional",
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
