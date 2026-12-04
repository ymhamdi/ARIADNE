import React from "react";
import { beforeEach, describe, expect, it } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { TrustSeal } from "@/features/trust-ledger/components/TrustSeal";
import { IntegrityLog } from "@/features/trust-ledger/components/IntegrityLog";
import { recordTrustedAction, resetSealStates, type SealState } from "@/features/trust-ledger/actions";
import { clearLedger } from "@/features/trust-ledger/ledger";

beforeEach(() => {
  clearLedger();
  resetSealStates();
});

async function signedState(): Promise<SealState> {
  const state = await recordTrustedAction({
    kind: "prescription.dispensed",
    actor: "pharmacist",
    subjectId: "disp-demo-001",
    payload: { dispense_id: "disp-demo-001", dispensed_quantity: 20 },
  });
  expect(state.status).toBe("signed");
  return state;
}

describe("TrustSeal", () => {
  it("always says simulated, in every state", async () => {
    const states: SealState[] = [
      { status: "signing" },
      { status: "unsigned", reason: "Web Crypto unavailable" },
      await signedState(),
    ];
    for (const state of states) {
      const { container, unmount } = render(<TrustSeal state={state} />);
      expect(container.textContent).toMatch(/simulated/);
      unmount();
    }
  });

  it("does not reuse the verification badge style", async () => {
    const { container } = render(<TrustSeal state={await signedState()} />);
    const seal = container.firstElementChild as HTMLElement;
    expect(seal.className).not.toMatch(/rounded-full/);
    expect(seal.className).toMatch(/font-mono/);
  });

  it("shows Not signed when signing failed", () => {
    render(<TrustSeal state={{ status: "unsigned", reason: "boom" }} />);
    expect(screen.getByText(/Not signed/)).toBeInTheDocument();
  });

  it("verifies for real and shows the tamper test failing", async () => {
    render(<TrustSeal state={await signedState()} />);
    fireEvent.click(screen.getByRole("button", { name: /Signed · Hedera \(simulated\)/ }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("Explorer link available in testnet mode");
    expect(dialog.querySelector("a")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Verify now/ }));
    await waitFor(() => expect(screen.getByText("Signature valid")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /Tamper test/ }));
    await waitFor(() => expect(screen.getByText(/verification fails/)).toBeInTheDocument());
  });
});

describe("IntegrityLog", () => {
  it("lists this session's receipts and verifies the chain", async () => {
    await signedState();
    render(<IntegrityLog />);
    expect(await screen.findByText("Medicine dispensed")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Verify whole chain/ }));
    await waitFor(() => expect(screen.getByText(/All 1 receipts check out/)).toBeInTheDocument());
  });
});
