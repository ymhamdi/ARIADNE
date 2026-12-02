import React from "react";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ActorRole } from "@/lib/types/contracts";

const { replace, authState } = vi.hoisted(() => ({
  replace: vi.fn(),
  authState: {
    isReady: true,
    user: null as { id: string } | null,
    workspace: { role: "patient" as ActorRole, organizationId: null, organizationName: null },
  },
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push: vi.fn() }),
}));

vi.mock("@/lib/auth/auth-context", () => ({
  useAuth: () => authState,
}));

import { WorkspaceRouteGuard } from "@/features/patient-dashboard";

function renderGuard() {
  return render(
    <WorkspaceRouteGuard requiredRole="patient">
      <p>Patient content</p>
    </WorkspaceRouteGuard>,
  );
}

describe("<WorkspaceRouteGuard />", () => {
  beforeEach(() => {
    replace.mockReset();
    authState.isReady = true;
    authState.user = { id: "00000000-0000-4000-8000-0000000000b1" };
    authState.workspace.role = "patient";
  });

  it("renders nothing protected and does not redirect while the session is loading", () => {
    authState.isReady = false;
    renderGuard();
    expect(screen.queryByText("Patient content")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Checking your session");
    expect(replace).not.toHaveBeenCalled();
  });

  it("sends signed-out users to /login", () => {
    authState.user = null;
    renderGuard();
    expect(screen.queryByText("Patient content")).not.toBeInTheDocument();
    expect(replace).toHaveBeenCalledWith("/login");
  });

  it("sends users with another active role to the role switcher", () => {
    authState.workspace.role = "clinician";
    renderGuard();
    expect(screen.queryByText("Patient content")).not.toBeInTheDocument();
    expect(replace).toHaveBeenCalledWith("/context");
  });

  it("lets a signed-out visitor browse synthetic data only when demo mode is on", () => {
    authState.user = null;
    render(
      <WorkspaceRouteGuard requiredRole="patient" allowSignedOutDemo>
        <p>Patient content</p>
      </WorkspaceRouteGuard>,
    );
    expect(screen.getByText("Patient content")).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent("Demo mode");
    expect(replace).not.toHaveBeenCalled();
  });

  it("still sends a signed-in user with another role to the role switcher in demo mode", () => {
    authState.workspace.role = "pharmacist";
    render(
      <WorkspaceRouteGuard requiredRole="patient" allowSignedOutDemo>
        <p>Patient content</p>
      </WorkspaceRouteGuard>,
    );
    expect(screen.queryByText("Patient content")).not.toBeInTheDocument();
    expect(replace).toHaveBeenCalledWith("/context");
  });

  it("renders the route for a signed-in patient", () => {
    renderGuard();
    expect(screen.getByText("Patient content")).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });
});
