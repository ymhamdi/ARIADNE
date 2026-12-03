import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WaselCareApiError } from "@/lib/api-client/client";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import {
  buildScope,
  buildSyntheticAccessHistory,
  CAREGIVER_PERMISSION_OPTIONS,
  createMockSharingApi,
  describeActions,
  SharingCenter,
  SYNTHETIC_INVITATION_CODE,
  type SharingApi,
} from "@/features/caregiver-access";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const NOW = new Date("2026-12-01T10:00:00Z");

function mockApi() {
  return createMockSharingApi({ now: () => NOW });
}

async function renderPage(api: SharingApi = mockApi()) {
  render(<SharingCenter patientId={PATIENT_ID} api={api} />);
  return screen.findByRole("list", { name: "Active caregivers" });
}

describe("<SharingCenter /> — who has access", () => {
  it("lists active caregivers with exactly what they can do, and keeps ended grants apart", async () => {
    const active = await renderPage();
    const cards = within(active).getAllByRole("article");
    expect(cards).toHaveLength(1);
    const can = within(cards[0]).getByRole("list", { name: "What they can do" });
    expect(within(can).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "See appointments",
      "See care tasks",
      "Mark care tasks as started or done",
    ]);
    const past = screen.getByRole("list", { name: "Past caregivers" });
    expect(within(past).getByText("Removed")).toBeInTheDocument();
    expect(within(past).getByText("Ended")).toBeInTheDocument();
    expect(within(past).queryByRole("button", { name: "Remove access" })).not.toBeInTheDocument();
  });

  it("removes access only after confirmation and moves the grant to the past list", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "revokeGrant");
    const active = await renderPage(api);
    fireEvent.click(within(active).getByRole("button", { name: "Remove access" }));
    expect(spy).not.toHaveBeenCalled();
    fireEvent.click(
      within(screen.getByRole("group", { name: "Confirm removing access" })).getByRole("button", {
        name: "Yes, remove access",
      }),
    );
    expect(await screen.findByText("No caregiver has access to your record.")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith(PATIENT_ID, expect.any(String));
    expect(within(screen.getByRole("list", { name: "Past caregivers" })).getAllByText("Removed")).toHaveLength(2);
  });

  it("keeps the grant active and explains when removal fails", async () => {
    const api = mockApi();
    vi.spyOn(api, "revokeGrant").mockRejectedValue(new WaselCareApiError(500, "HTTP_ERROR", "Boom", {}, "req_s1"));
    const active = await renderPage(api);
    fireEvent.click(within(active).getByRole("button", { name: "Remove access" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, remove access" }));
    expect(await screen.findByText(/Something went wrong/)).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "Active caregivers" })).getByText("Active")).toBeInTheDocument();
  });

  it("shows recent access, including refused attempts", async () => {
    await renderPage();
    const history = await screen.findByRole("list", { name: "Recent access by other people" });
    expect(within(history).getByText("A caregiver: view appointments")).toBeInTheDocument();
    expect(within(history).getByText("A caregiver was refused: view appointments")).toBeInTheDocument();
  });

  it("does not let the patient's own page views hide a doctor's access", async () => {
    const [template] = buildSyntheticAccessHistory(NOW);
    const own = Array.from({ length: 40 }, (_, i) => ({
      ...template,
      id: `own-${i}`,
      actor_user_id: SYNTHETIC_PATIENT_IDS.userId,
      actor_role: "patient",
      action: "patient.me.read",
    }));
    const doctor = { ...template, id: "doctor", actor_role: "clinician", action: "patient.summary.read" };
    await renderPage(createMockSharingApi({ now: () => NOW, history: [...own, doctor] }));
    const history = await screen.findByRole("list", { name: "Recent access by other people" });
    expect(within(history).getAllByRole("listitem")).toHaveLength(1);
    expect(within(history).getByText("A clinician: patient summary read")).toBeInTheDocument();
  });
});

describe("<SharingCenter /> — inviting", () => {
  it("never offers a full-access option", async () => {
    await renderPage();
    const form = screen.getByRole("form", { name: "Invite a caregiver" });
    expect(within(form).getAllByRole("checkbox")).toHaveLength(CAREGIVER_PERMISSION_OPTIONS.length);
    expect(within(form).queryByText(/full access|everything|all records/i)).not.toBeInTheDocument();
  });

  it("sends only the chosen actions and categories, with an end date", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "inviteCaregiver");
    await renderPage(api);
    const form = screen.getByRole("form", { name: "Invite a caregiver" });
    fireEvent.change(within(form).getByLabelText("Their email or phone number"), {
      target: { value: " helper@example.org " },
    });
    fireEvent.click(within(form).getByLabelText(/See your upcoming appointments/));
    fireEvent.click(within(form).getByLabelText("1 week"));
    fireEvent.click(within(form).getByRole("button", { name: "Create invitation" }));

    expect(await screen.findByText("Invitation created")).toBeInTheDocument();
    const [, body] = spy.mock.calls[0];
    expect(body.invited_contact).toBe("helper@example.org");
    expect(body.requested_actions).toEqual(["view_appointments"]);
    expect(body.requested_categories).toEqual(["appointments"]);
    const days = (new Date(body.valid_until).getTime() - Date.now()) / 86_400_000;
    expect(days).toBeGreaterThan(6.9);
    expect(days).toBeLessThan(7.1);
    expect(screen.getByText("helper@example.org")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Waiting to be accepted" })).toBeInTheDocument();
  });

  it("lists invitations from earlier visits and withdraws one", async () => {
    const api = mockApi();
    const { invitation } = await api.inviteCaregiver(PATIENT_ID, {
      invited_contact: "wrong.person@example.org",
      requested_actions: ["view_appointments"],
      requested_categories: ["appointments"],
      valid_until: "2026-12-08T10:00:00.000Z",
    });
    const spy = vi.spyOn(api, "cancelInvitation");
    await renderPage(api);
    fireEvent.click(
      await screen.findByRole("button", { name: "Cancel the invitation for wrong.person@example.org" }),
    );
    await waitFor(() => expect(screen.queryByText("wrong.person@example.org")).not.toBeInTheDocument());
    expect(spy).toHaveBeenCalledWith(PATIENT_ID, invitation.id);
  });

  it("shows the one-time code to hand over, and hides it when the next invitation starts", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    await renderPage();
    const form = screen.getByRole("form", { name: "Invite a caregiver" });
    fireEvent.change(within(form).getByLabelText("Their email or phone number"), {
      target: { value: "helper@example.org" },
    });
    fireEvent.click(within(form).getByLabelText(/See your upcoming appointments/));
    fireEvent.click(within(form).getByRole("button", { name: "Create invitation" }));

    const code = (await screen.findByLabelText("Invitation code")).textContent;
    expect(code).toContain(SYNTHETIC_INVITATION_CODE);
    expect(screen.getByText(/ARIADNE does not send it/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Copy code" }));
    expect(await screen.findByRole("button", { name: "Copied" })).toBeInTheDocument();
    expect(writeText).toHaveBeenCalledWith(code);

    fireEvent.submit(form);
    expect(screen.queryByLabelText("Invitation code")).not.toBeInTheDocument();
    vi.unstubAllGlobals();
  });

  it("asks for a contact and at least one permission before sending", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "inviteCaregiver");
    await renderPage(api);
    const form = screen.getByRole("form", { name: "Invite a caregiver" });
    fireEvent.submit(form);
    expect(await screen.findByText("Enter their email address or phone number.")).toBeInTheDocument();
    fireEvent.change(within(form).getByLabelText("Their email or phone number"), { target: { value: "a@example.org" } });
    fireEvent.submit(form);
    expect(await screen.findByText("Choose at least one thing they can see or do.")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });

  it("shows the server's error when the invitation endpoint is unavailable", async () => {
    const api = mockApi();
    vi.spyOn(api, "inviteCaregiver").mockRejectedValue(
      new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "Not found", {}, "req_s2"),
    );
    await renderPage(api);
    const form = screen.getByRole("form", { name: "Invite a caregiver" });
    fireEvent.change(within(form).getByLabelText("Their email or phone number"), { target: { value: "a@example.org" } });
    fireEvent.click(within(form).getByLabelText(/See your care tasks/));
    fireEvent.click(within(form).getByRole("button", { name: "Create invitation" }));
    expect(await screen.findByText("Not found")).toBeInTheDocument();
    expect(screen.queryByText("Invitation created")).not.toBeInTheDocument();
  });
});

describe("caregiver permissions", () => {
  it("merges the chosen options without duplicates", () => {
    expect(buildScope(["care_tasks_view", "care_tasks_manage"])).toEqual({
      actions: ["manage_care_tasks", "view_care_tasks"],
      categories: ["care_tasks"],
    });
    expect(buildScope([])).toEqual({ actions: [], categories: [] });
  });

  it("shows unknown permission names instead of hiding them", () => {
    expect(describeActions(["manage_reminders"])).toEqual(["Other permission: manage reminders"]);
  });
});
