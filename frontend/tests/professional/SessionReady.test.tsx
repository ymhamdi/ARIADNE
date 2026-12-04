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

const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useParams: () => ({ patientId: "00000000-0000-4000-8000-0000000000a1" }),
  useRouter: () => router,
}));

const fetchSpy = vi.fn<typeof fetch>(async () =>
  Response.json({ error: { code: "INTERNAL_ERROR", message: "Synthetic outage", details: {} } }, { status: 503 }),
);

beforeEach(() => {
  fetchSpy.mockClear();
  router.replace.mockClear();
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

    // The shell names the restored role and organisation (readable role names since the UI polish).
    const roleName = { clinician: "Clinician", clinic_staff: "Clinic staff", pharmacist: "Pharmacist" }[role as string] ?? role;
    expect(await screen.findByText(`${roleName} · Synthetic Org`)).toBeInTheDocument();
    await waitFor(() => expect(fetchSpy).toHaveBeenCalled());
    for (const [, init] of fetchSpy.mock.calls) {
      const headers = init?.headers as Headers;
      expect(headers.get("Authorization")).toBe("Bearer synthetic-token");
      expect(headers.get("X-Active-Role")).toBe(role);
      expect(headers.get("X-Organization-Id")).toBe("synthetic-org");
    }
  });
});

describe("Professional pages for the wrong visitor", () => {
  const pages = [
    ["doctor", DoctorLayout, DoctorDashboardPage],
    ["clinic", ClinicLayout, ClinicDashboardPage],
    ["pharmacy", PharmacyLayout, PharmacyDashboardPage],
  ] as const;

  it.each(pages)("%s: a signed-out visitor goes to sign-in and nothing is requested", async (_name, Layout, Page) => {
    render(
      <AuthProvider>
        <Layout>
          <Page />
        </Layout>
      </AuthProvider>,
    );
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it.each(pages)("%s: a signed-in patient goes to the workspace picker and nothing is requested", async (_name, Layout, Page) => {
    saveSession("patient");
    render(
      <AuthProvider>
        <Layout>
          <Page />
        </Layout>
      </AuthProvider>,
    );
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/context"));
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});
