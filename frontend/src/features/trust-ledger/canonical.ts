/**
 * Deterministic JSON and SHA hashing for the trust layer.
 *
 * REAL: the hashes are computed with Web Crypto (`crypto.subtle`). Two payloads with the same content
 * give the same hash whatever the order of their keys.
 */

export type CanonicalValue =
  | string
  | number
  | boolean
  | null
  | CanonicalValue[]
  | { [key: string]: CanonicalValue | undefined };

/** JSON with keys sorted at every level and no whitespace. `undefined` members are dropped, as in JSON. */
export function canonicalJson(value: unknown): string {
  if (value === null) return "null";
  if (Array.isArray(value)) {
    return `[${value.map((item) => (item === undefined ? "null" : canonicalJson(item))).join(",")}]`;
  }
  switch (typeof value) {
    case "string":
    case "boolean":
      return JSON.stringify(value);
    case "number":
      if (!Number.isFinite(value)) throw new TypeError("Cannot canonicalise a non-finite number.");
      return JSON.stringify(value);
    case "object": {
      const record = value as Record<string, unknown>;
      const members = Object.keys(record)
        .filter((key) => record[key] !== undefined)
        .sort()
        .map((key) => `${JSON.stringify(key)}:${canonicalJson(record[key])}`);
      return `{${members.join(",")}}`;
    }
    default:
      throw new TypeError(`Cannot canonicalise a value of type ${typeof value}.`);
  }
}

export function getSubtle(): SubtleCrypto {
  const subtle = globalThis.crypto?.subtle;
  if (!subtle) throw new Error("Web Crypto (crypto.subtle) is not available in this browser.");
  return subtle;
}

export function bytesToHex(bytes: ArrayBuffer | Uint8Array): string {
  const view = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  return Array.from(view, (b) => b.toString(16).padStart(2, "0")).join("");
}

export function hexToBytes(hex: string): Uint8Array<ArrayBuffer> {
  if (hex.length % 2 !== 0 || /[^0-9a-f]/i.test(hex)) throw new Error("Invalid hex string.");
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i += 1) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  return out;
}

export async function sha256Hex(data: string | Uint8Array<ArrayBuffer>): Promise<string> {
  const bytes = typeof data === "string" ? new TextEncoder().encode(data) : data;
  return bytesToHex(await getSubtle().digest("SHA-256", bytes));
}

export async function sha384Hex(data: Uint8Array<ArrayBuffer>): Promise<string> {
  return bytesToHex(await getSubtle().digest("SHA-384", data));
}

/** SHA-256 of the canonical JSON of `payload`, as lowercase hex. */
export async function canonicalHash(payload: unknown): Promise<string> {
  return sha256Hex(canonicalJson(payload));
}
