import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WaselCareApiError } from "@/lib/api-client/client";
import { createMockCareApi, SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import {
  abilitiesOf,
  buildSyntheticCaregiverLinks,
  CaregiverHome,
  createLiveCaregiverPortalApi,
  createLiveSharingApi,
  createMockCaregiverPortalApi,
  SYNTHETIC_INVITATION_CODE,
  type CaregiverPatientLinkDTO,
} from "@/features/caregiver-access";

const NOW = new Date("2026-12-01T10:00:00Z");
const [BASE_LINK] = buildSyntheticCaregiverLinks(NOW);

function link(overrides: Partial<CaregiverPatientLinkDTO>): CaregiverPatientLinkDTO {
  return { ...BASE_LINK, ...overrides };
}

function renderHome(links: CaregiverPatientLinkDTO[], careApi = createMockCareApi({ now: () => NOW })) {
  render(
    <CaregiverHome portalApi={createMockCaregiverPortalApi({ links })} careApi={careApi} now={NOW} />,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("<CaregiverHome /> — scoped view", () => {
  it("shows appointments and updatable tasks when both are shared", async () => {
    renderHome([BASE_LINK]);
    expect(await screen.findByRole("heading", { name: "Salma Testpatient (synthetic)" })).toBeInTheDocument();
    expect(await screen.findByRole("list", { name: "Shared appointments" })).toBeInTheDocument();
    const tasks = await screen.findByRole("list", { name: "Shared care tasks" });
    expect(within(tasks).getAllByRole("button", { name: "Mark as done" }).length).toBeGreaterThan(0);
  });

  it("never renders or requests a category that was not shared", async () => {
    const careApi = createMockCareApi({ now: () => NOW });
    const tasksSpy = vi.spyOn(careApi, "listCareTasks");
    renderHome(
      [link({ permitted_actions: ["view_appointments"], data_categories: ["appointments"] })],
      careApi,
    );
    expect(await screen.findByRole("list", { name: "Shared appointments" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Care tasks" })).not.toBeInTheDocument();
    expect(screen.queryByText(/Allerg|Diagnos|Medicine name|Prescription/i)).not.toBeInTheDocument();
    expect(tasksSpy).not.toHaveBeenCalled();
  });

  it("needs both the action and the category: an action alone shows nothing", async () => {
    renderHome([link({ permitted_actions: ["view_care_tasks"], data_categories: ["appointments"] })]);
    expect(await screen.findByText("Nothing you can view here yet.")).toBeInTheDocument();
  });

  it("shows tasks read-only without the manage permission", async () => {
    renderHome([link({ permitted_actions: ["view_care_tasks"], data_categories: ["care_tasks"] })]);
    const tasks = await screen.findByRole("list", { name: "Shared care tasks" });
    expect(within(tasks).queryByRole("button")).not.toBeInTheDocument();
    expect(screen.getByText("You can see these tasks but not update them.")).toBeInTheDocument();
  });

  it("tells the caregiver calmly when access was removed", async () => {
    const careApi = createMockCareApi({ now: () => NOW });
    vi.spyOn(careApi, "listAppointments").mockRejectedValue(
      new WaselCareApiError(403, "CONSENT_REVOKED_OR_EXPIRED", "Grant revoked"),
    );
    renderHome([link({ permitted_actions: ["view_appointments"], data_categories: ["appointments"] })], careApi);
    expect(await screen.findByText("Your access has ended.")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Shared appointments" })).not.toBeInTheDocument();
  });

  it("lets the caregiver switch between people", async () => {
    const other = link({
      grant_id: "00000000-0000-4000-8000-00000000c9b9",
      patient_display_name: "Second Person (synthetic)",
      permitted_actions: ["view_care_tasks"],
      data_categories: ["care_tasks"],
    });
    renderHome([BASE_LINK, other]);
    const group = await screen.findByRole("group", { name: "Choose a person" });
    fireEvent.click(within(group).getByRole("button", { name: "Second Person (synthetic)" }));
    expect(await screen.findByRole("heading", { name: "Second Person (synthetic)" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Appointments" })).not.toBeInTheDocument();
  });
});

describe("<CaregiverHome /> — states", () => {
  it("adds the person once the invitation code is accepted", async () => {
    renderHome([]);
    const form = await screen.findByRole("form", { name: "Accept an invitation" });
    fireEvent.change(within(form).getByLabelText("Invitation code"), {
      target: { value: ` ${SYNTHETIC_INVITATION_CODE} ` },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Accept invitation" }));
    expect(await screen.findByText("Invitation accepted")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: BASE_LINK.patient_display_name })).toBeInTheDocument();
  });

  it.each([
    [404, "RESOURCE_NOT_FOUND", "Code not recognised"],
    [400, "INVALID_STATE_TRANSITION", "Code already used"],
    [403, "CONSENT_REVOKED_OR_EXPIRED", "Code no longer valid"],
  ] as const)("explains a refused code (%s %s)", async (status, code, title) => {
    const portalApi = createMockCaregiverPortalApi({ links: [] });
    vi.spyOn(portalApi, "acceptInvitation").mockRejectedValue(new WaselCareApiError(status, code, "Refused"));
    render(<CaregiverHome portalApi={portalApi} careApi={createMockCareApi()} />);
    const form = await screen.findByRole("form", { name: "Accept an invitation" });
    fireEvent.change(within(form).getByLabelText("Invitation code"), { target: { value: "some-code" } });
    fireEvent.submit(form);
    expect(await screen.findByText(title)).toBeInTheDocument();
    expect(screen.queryByText("Invitation accepted")).not.toBeInTheDocument();
  });

  it("shows an empty state when nobody has shared access", async () => {
    renderHome([]);
    expect(await screen.findByText("Nobody has shared access with you yet.")).toBeInTheDocument();
    expect(screen.getByText("Synthetic demo data")).toBeInTheDocument();
  });
});

describe("abilitiesOf", () => {
  it("treats manage as including view, but only inside the shared category", () => {
    expect(abilitiesOf(["manage_care_tasks"], ["care_tasks"])).toEqual({
      appointments: false,
      viewTasks: true,
      manageTasks: true,
    });
    expect(abilitiesOf(["manage_care_tasks"], [])).toEqual({ appointments: false, viewTasks: false, manageTasks: false });
  });
});

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("createLiveCaregiverPortalApi", () => {
  it("lists people by initials and accepts a code", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        json([
          {
            grant_id: "g1",
            patient_id: "p1",
            patient_initials: "S. T.",
            relationship_label: "Mother",
            permitted_actions: ["view_care_tasks"],
            data_categories: ["care_tasks"],
            valid_until: null,
          },
        ]),
      )
      .mockResolvedValueOnce(json({ invitation: {}, grant: {} }));
    const api = createLiveCaregiverPortalApi({ accessToken: "jwt_tok", activeRole: "caregiver" });

    const [person] = await api.listMyPatients();
    expect(person.patient_display_name).toBe("S. T. (Mother)");
    expect(person.permitted_actions).toEqual(["view_care_tasks"]);
    expect(new URL(fetchMock.mock.calls[0][0] as string).pathname).toMatch(/\/caregivers\/patients$/);

    await api.acceptInvitation("a/b");
    const [url, init] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(new URL(url).pathname).toMatch(/\/caregivers\/invitations\/a%2Fb\/accept$/);
    expect(init.method).toBe("POST");
  });
});

describe("createLiveSharingApi", () => {
  it("calls Member 1's grant endpoints and Member 2's invitation endpoint", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(json([]))
      .mockResolvedValueOnce(json({ id: "g1", status: "revoked" }))
      .mockResolvedValueOnce(json({ invitation: { id: "i1" }, invitation_token: "t" }, 201))
      .mockResolvedValueOnce(json({ items: [], total: 0, limit: 20, offset: 0, has_more: false }));
    const api = createLiveSharingApi({ accessToken: "jwt_tok", activeRole: "patient" });
    const id = SYNTHETIC_PATIENT_IDS.patientId;
    const call = (n: number) => {
      const [url, init] = fetchMock.mock.calls[n] as [string, RequestInit];
      return { path: new URL(url).pathname, query: new URL(url).searchParams, init };
    };

    await api.listGrants(id);
    expect(call(0).path).toMatch(new RegExp(`/patients/${id}/access-grants$`));
    await api.revokeGrant(id, "g1");
    expect(call(1).path).toMatch(new RegExp(`/patients/${id}/access-grants/g1$`));
    expect(call(1).init.method).toBe("DELETE");
    await api.inviteCaregiver(id, {
      invited_contact: "a@example.org",
      requested_actions: ["view_appointments"],
      requested_categories: ["appointments"],
      valid_until: "2026-12-08T10:00:00.000Z",
    });
    expect(call(2).path).toMatch(new RegExp(`/patients/${id}/caregivers/invitations$`));
    expect(call(2).init.method).toBe("POST");
    await api.listAccessHistory(id);
    expect(call(3).path).toMatch(new RegExp(`/patients/${id}/access-history$`));
    expect(call(3).query.get("limit")).toBe("20");
    expect(call(3).query.get("exclude_own")).toBe("true");
  });
});
