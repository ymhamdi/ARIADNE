import React from "react";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AIStatusBadge, ProvenanceBadge } from "@/components/ui";
import { apiRequest } from "@/lib/api-client/client";

describe("Provenance & AI Badges", () => {
  it("renders distinct badges for verification and AI draft statuses", () => {
    render(
      <div>
        <ProvenanceBadge status="clinician_verified" />
        <ProvenanceBadge status="ai_extracted" />
        <AIStatusBadge status="draft" />
      </div>,
    );

    expect(screen.getByText("Clinician Verified")).toBeInTheDocument();
    expect(screen.getByText("AI Extracted — Review Needed")).toBeInTheDocument();
    expect(screen.getByText("AI Draft — Requires Review")).toBeInTheDocument();
  });
});

describe("API Client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("injects context headers and parses structured ErrorResponse", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "ACCESS_DENIED_SCOPE",
            message: "Outside role scope.",
            details: {},
            request_id: "req_123",
            timestamp: "2026-12-01T10:00:00Z",
          },
        }),
        { status: 403, headers: { "Content-Type": "application/json" } },
      ),
    );

    await expect(
      apiRequest(
        "/patients/abc/summary",
        { method: "GET" },
        { accessToken: "jwt_tok", activeRole: "pharmacist", organizationId: "org_1" },
      ),
    ).rejects.toMatchObject({
      status: 403,
      code: "ACCESS_DENIED_SCOPE",
      requestId: "req_123",
    });

    const calledHeaders = fetchMock.mock.calls[0]?.[1]?.headers as Headers;
    expect(calledHeaders.get("Authorization")).toBe("Bearer jwt_tok");
    expect(calledHeaders.get("X-Active-Role")).toBe("pharmacist");
    expect(calledHeaders.get("X-Organization-Id")).toBe("org_1");
  });
});
