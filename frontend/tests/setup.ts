import "@testing-library/jest-dom/vitest";
import { webcrypto } from "node:crypto";

// jsdom may not expose crypto.subtle; the trust-ledger tests need real Web Crypto.
if (!globalThis.crypto?.subtle) {
  Object.defineProperty(globalThis, "crypto", { value: webcrypto, configurable: true });
}
