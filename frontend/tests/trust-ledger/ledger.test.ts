import { beforeEach, describe, expect, it } from "vitest";
import { resetActorKeys } from "@/features/trust-ledger/keys";
import { signRecord, type TrustPayload } from "@/features/trust-ledger/sign";
import {
  clearLedger,
  createSimulatedHederaAdapter,
  getLedgerAdapter,
  HEDERA_CONSENSUS_TIMESTAMP,
  HEDERA_ENTITY_ID,
  HEDERA_TRANSACTION_ID,
  MOCK_ADAPTER,
} from "@/features/trust-ledger/ledger";

async function anchor(adapter: ReturnType<typeof createSimulatedHederaAdapter>, n: number) {
  const payload: TrustPayload = { fact_id: `fact-demo-${n}`, decision: "confirmed" };
  const record = await signRecord("fact.confirmed", payload, "patient");
  return adapter.anchor({ kind: "fact.confirmed", actor: "patient", subjectId: `fact-demo-${n}`, payload, record });
}

beforeEach(() => {
  clearLedger();
  resetActorKeys();
});

describe("simulated Hedera ledger", () => {
  it("is labelled as a mock adapter", () => {
    expect(MOCK_ADAPTER).toBe(true);
    expect(getLedgerAdapter().simulated).toBe(true);
  });

  it("issues Hedera-format IDs, increasing sequence numbers and a valid chain", async () => {
    const adapter = createSimulatedHederaAdapter();
    const first = await anchor(adapter, 1);
    const second = await anchor(adapter, 2);
    expect(first.topicId).toMatch(HEDERA_ENTITY_ID);
    expect(first.transactionId).toMatch(HEDERA_TRANSACTION_ID);
    expect(first.consensusTimestamp).toMatch(HEDERA_CONSENSUS_TIMESTAMP);
    expect([first.sequenceNumber, second.sequenceNumber]).toEqual([1, 2]);
    expect(second.consensusTimestamp > first.consensusTimestamp || second.consensusTimestamp.length > first.consensusTimestamp.length).toBe(true);
    expect(first.runningHash).toMatch(/^[0-9a-f]{96}$/);
    expect(first.simulated).toBe(true);
    expect((await adapter.verifyChain()).ok).toBe(true);
  });

  it("keeps receipts in sessionStorage", async () => {
    const adapter = createSimulatedHederaAdapter();
    await anchor(adapter, 1);
    const stored = window.sessionStorage.getItem("waselcare.trust-ledger.v1") ?? "";
    expect(stored).toContain("fact-demo-1");
    // Only the public key travels; private keys are non-extractable and never serialised.
    expect(stored).not.toMatch(/privateKey|"d":/);
  });

  it("breaks the chain when a past receipt is edited", async () => {
    const adapter = createSimulatedHederaAdapter();
    await anchor(adapter, 1);
    await anchor(adapter, 2);
    await anchor(adapter, 3);
    const receipts = adapter.getReceipts();

    const editedPayload = structuredClone(receipts);
    editedPayload[0].payload = { ...editedPayload[0].payload, decision: "rejected" };
    const a = await adapter.verifyChain(editedPayload);
    expect(a.ok).toBe(false);
    expect(a.brokenAt).toBe(1);

    const editedHash = structuredClone(receipts);
    editedHash[1].runningHash = "0".repeat(96);
    const b = await adapter.verifyChain(editedHash);
    expect(b.ok).toBe(false);
    expect(b.brokenAt).toBe(2);

    const editedSubject = structuredClone(receipts);
    editedSubject[0].subjectId = "fact-demo-999";
    expect((await adapter.verifyChain(editedSubject)).ok).toBe(false);
  });

  it("refuses testnet mode clearly", () => {
    expect(() => getLedgerAdapter("testnet")).toThrow(/not implemented/);
  });
});
