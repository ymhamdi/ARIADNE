import { beforeEach, describe, expect, it } from "vitest";
import { canonicalHash, canonicalJson } from "@/features/trust-ledger/canonical";
import { resetActorKeys } from "@/features/trust-ledger/keys";
import { signRecord, verifySignedRecord } from "@/features/trust-ledger/sign";
import { tamperedCopy } from "@/features/trust-ledger/components/ReceiptDrawer";

// Synthetic payload only (AGENTS.md rule 5).
const PAYLOAD = {
  dispense_id: "disp-demo-001",
  prescription_id: "rx-demo-001",
  dispensed_quantity: 20,
  dispense_type: "partial",
};

beforeEach(() => resetActorKeys());

describe("canonical hash", () => {
  it("is the same whatever the key order", async () => {
    const a = { b: 1, a: { y: [1, 2, { z: true, x: null }], x: "é" } };
    const b = { a: { x: "é", y: [1, 2, { x: null, z: true }] }, b: 1 };
    expect(canonicalJson(a)).toBe(canonicalJson(b));
    expect(canonicalJson(a)).toBe('{"a":{"x":"é","y":[1,2,{"x":null,"z":true}]},"b":1}');
    expect(await canonicalHash(a)).toBe(await canonicalHash(b));
    expect(await canonicalHash(a)).toMatch(/^[0-9a-f]{64}$/);
  });

  it("changes when one value changes", async () => {
    expect(await canonicalHash({ q: 20 })).not.toBe(await canonicalHash({ q: 21 }));
  });
});

describe("sign and verify", () => {
  it("verifies a freshly signed record", async () => {
    const record = await signRecord("prescription.dispensed", PAYLOAD, "pharmacist");
    expect(["Ed25519", "ECDSA-P256-SHA256"]).toContain(record.algorithm);
    expect(record.hash).toMatch(/^[0-9a-f]{64}$/);
    const result = await verifySignedRecord("prescription.dispensed", PAYLOAD, "pharmacist", record);
    expect(result.ok).toBe(true);
  });

  it("fails on a payload with one character changed", async () => {
    const record = await signRecord("prescription.dispensed", PAYLOAD, "pharmacist");
    const { copy } = tamperedCopy(PAYLOAD);
    expect(copy).not.toEqual(PAYLOAD);
    const result = await verifySignedRecord("prescription.dispensed", copy, "pharmacist", record);
    expect(result.ok).toBe(false);
    expect(result.reason).toMatch(/no longer matches/);
  });

  it("fails when the hash is kept but the signature is from another key", async () => {
    const record = await signRecord("fact.confirmed", PAYLOAD, "patient");
    const other = await signRecord("fact.confirmed", PAYLOAD, "doctor");
    const result = await verifySignedRecord("fact.confirmed", PAYLOAD, "patient", {
      ...record,
      signature: other.signature,
    });
    expect(result.ok).toBe(false);
  });

  it("does not let the tamper test touch the original payload", () => {
    const original = { ...PAYLOAD };
    tamperedCopy(original);
    expect(original).toEqual(PAYLOAD);
  });
});
