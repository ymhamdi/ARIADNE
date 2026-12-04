/**
 * Real signatures over a canonical hash.
 *
 * REAL: `signRecord` hashes the canonical JSON of the payload with SHA-256 and signs the 32 hash bytes
 * with the actor's session key. `verifySignedRecord` recomputes the hash from the payload it is given
 * and checks the signature with the public key. Nothing here is simulated.
 */
import { canonicalHash, getSubtle, hexToBytes, bytesToHex } from "@/features/trust-ledger/canonical";
import {
  ALGORITHM_PARAMS,
  fingerprintOf,
  getActorKey,
  type SignatureAlgorithm,
  type TrustActor,
} from "@/features/trust-ledger/keys";

/** The clinical actions that get a signature. */
export type TrustActionKind =
  | "clinical_note.signed"
  | "prescription.dispensed"
  | "consent.granted"
  | "consent.revoked"
  | "fact.confirmed"
  | "fact.corrected";

export const ACTION_LABELS: Record<TrustActionKind, string> = {
  "clinical_note.signed": "Clinical note signed",
  "prescription.dispensed": "Medicine dispensed",
  "consent.granted": "Caregiver access offered",
  "consent.revoked": "Caregiver access removed",
  "fact.confirmed": "Fact confirmed",
  "fact.corrected": "Fact corrected",
};

/** What is signed. Keep it minimal: identifiers and decisions, no free clinical text. */
export type TrustPayload = Record<string, string | number | boolean | null>;

export interface SignedRecord {
  /** SHA-256 of the canonical JSON of `{kind, actor, payload}`, hex. */
  hash: string;
  /** Signature over the 32 hash bytes, hex. */
  signature: string;
  /** Raw public key, hex. */
  publicKey: string;
  algorithm: SignatureAlgorithm;
  /** ISO time the browser signed. */
  signedAt: string;
}

export interface VerificationResult {
  ok: boolean;
  /** Plain-language reason, for the screen. */
  reason: string;
  recomputedHash: string | null;
}

/** The exact object that is hashed: the action kind and the signer are covered by the signature too. */
export function signedEnvelope(kind: TrustActionKind, actor: TrustActor, payload: TrustPayload) {
  return { kind, actor, payload };
}

export async function signRecord(
  kind: TrustActionKind,
  payload: TrustPayload,
  actor: TrustActor,
  now: () => Date = () => new Date(),
): Promise<SignedRecord> {
  const key = await getActorKey(actor);
  const hash = await canonicalHash(signedEnvelope(kind, actor, payload));
  const signature = await getSubtle().sign(ALGORITHM_PARAMS[key.algorithm].sign, key.privateKey, hexToBytes(hash));
  return {
    hash,
    signature: bytesToHex(signature),
    publicKey: key.publicKeyHex,
    algorithm: key.algorithm,
    signedAt: now().toISOString(),
  };
}

export async function verifySignedRecord(
  kind: TrustActionKind,
  payload: TrustPayload,
  actor: TrustActor,
  record: Pick<SignedRecord, "hash" | "signature" | "publicKey" | "algorithm">,
): Promise<VerificationResult> {
  let recomputedHash: string | null = null;
  try {
    recomputedHash = await canonicalHash(signedEnvelope(kind, actor, payload));
    if (recomputedHash !== record.hash) {
      return { ok: false, reason: "The content no longer matches its hash.", recomputedHash };
    }
    const params = ALGORITHM_PARAMS[record.algorithm];
    if (!params) return { ok: false, reason: "Unknown signature algorithm.", recomputedHash };
    const publicKey = await getSubtle().importKey("raw", hexToBytes(record.publicKey), params.import, false, ["verify"]);
    const valid = await getSubtle().verify(params.sign, publicKey, hexToBytes(record.signature), hexToBytes(record.hash));
    return valid
      ? { ok: true, reason: "Hash and signature match.", recomputedHash }
      : { ok: false, reason: "The signature does not match this content.", recomputedHash };
  } catch (err) {
    return {
      ok: false,
      reason: `Verification could not run: ${err instanceof Error ? err.message : "unknown error"}.`,
      recomputedHash,
    };
  }
}

export { fingerprintOf };
