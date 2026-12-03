import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import {
  ConditionCaseBadges,
  ConditionModulesSlot,
  type ConditionBadgeItem,
} from "@/features/conditions";

describe("ConditionRegistry UI Slot & Badges", () => {
  it("renders empty notice when no cases are registered", () => {
    render(<ConditionCaseBadges cases={[]} />);
    expect(screen.getByText("No specialist condition cases registered.")).toBeInTheDocument();
  });

  it("renders fallback module slots when specialist renderers are not registered", () => {
    const cases: ConditionBadgeItem[] = [
      { id: "case-cancer-1", module_type: "cancer", status: "active" },
      { id: "case-diabetes-1", module_type: "diabetes", status: "remission" },
    ];
    render(<ConditionModulesSlot patientId="pat-1" cases={cases} viewerMode="clinician" canEdit />);

    expect(screen.getByText("Oncology · active")).toBeInTheDocument();
    expect(screen.getByText("Diabetes · remission")).toBeInTheDocument();
    expect(screen.getByText("Oncology Care Module")).toBeInTheDocument();
    expect(screen.getByText("Diabetes Care Module")).toBeInTheDocument();
  });

  it("mounts custom renderers and disables editing on closed cases", () => {
    const cases: ConditionBadgeItem[] = [
      { id: "case-1", module_type: "diabetes", status: "active" },
      { id: "case-2", module_type: "cancer", status: "closed" },
    ];
    render(
      <ConditionModulesSlot
        patientId="pat-1"
        cases={cases}
        viewerMode="clinician"
        canEdit
        renderers={{
          diabetes: ({ caseId, canEdit }) => (
            <div data-testid="diabetes-plugin">
              Diabetes plugin {caseId} editable={String(canEdit)}
            </div>
          ),
          cancer: ({ caseId, canEdit }) => (
            <div data-testid="cancer-plugin">
              Cancer plugin {caseId} editable={String(canEdit)}
            </div>
          ),
        }}
      />,
    );

    expect(screen.getByTestId("diabetes-plugin")).toHaveTextContent(
      "Diabetes plugin case-1 editable=true",
    );
    expect(screen.getByTestId("cancer-plugin")).toHaveTextContent(
      "Cancer plugin case-2 editable=false",
    );
  });
});
