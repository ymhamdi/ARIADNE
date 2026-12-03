import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ClinicLayout from "@/app/(clinic)/layout";
import ClinicDashboardPage from "@/app/(clinic)/clinic/dashboard/page";
import DoctorLayout from "@/app/(doctor)/layout";
import DoctorDashboardPage from "@/app/(doctor)/doctor/dashboard/page";
import DoctorPatientPage from "@/app/(doctor)/doctor/patients/[patientId]/page";
import PharmacyLayout from "@/app/(pharmacy)/layout";
import PharmacyDashboardPage from "@/app/(pharmacy)/pharmacy/dashboard/page";
import { AuthProvider } from "@/lib/auth/auth-context";

vi.mock("next/navigation", () => ({
  useParams: () => ({ patientId: "00000000-0000-4000-8000-0000000000a1" }),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));

const fetchSpy = vi.fn<typeof fetch>(async () =>
  Response.json({ error: { code: "INTERNAL_ERROR", message: "Synthetic outage", details: {} } }, { status: 503 }),
);

beforeEach(() => {
  fetchSpy.mockClear();
  vi.stubGlobal("fetch", fetchSpy);
});

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

function saveSession(role: string) {
  window.sessionStorage.setItem(
    "waselcare_session_v1",
    JSON.stringify({
      user: { id: "synthetic-user", display_name: "Synthetic User" },
      accessToken: "synthetic-token",
      memberships: [],
      workspace: { role, organizationId: "synthetic-org", organizationName: "Synthetic Org" },
    }),
  );
}

describe("Professional pages after a full page load", () => {
  it.each([
    ["doctor roster", "clinician", DoctorLayout, DoctorDashboardPage],
    ["doctor patient page", "clinician", DoctorLayout, DoctorPatientPage],
    ["clinic portal", "clinic_staff", ClinicLayout, ClinicDashboardPage],
    ["pharmacy portal", "pharmacist", PharmacyLayout, PharmacyDashboardPage],
  ])("%s: every request carries the saved session", async (_name, role, Layout, Page) => {
    saveSession(role);
    render(
      <AuthProvider>
        <Layout>
          <Page />
        </Layout>
      </AuthProvider>,
    );

    expect(await screen.findByText(`Role: ${role} · Synthetic Org`)).toBeInTheDocument();
    await waitFor(() => expect(fetchSpy).toHaveBeenCalled());
    for (const [, init] of fetchSpy.mock.calls) {
      const headers = init?.headers as Headers;
      expect(headers.get("Authorization")).toBe("Bearer synthetic-token");
      expect(headers.get("X-Active-Role")).toBe(role);
      expect(headers.get("X-Organization-Id")).toBe("synthetic-org");
    }
  });
});
