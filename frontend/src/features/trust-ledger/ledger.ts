/**
 * MOCK_ADAPTER — simulated Hedera Consensus Service ledger.
 *
 * NOT a real integration (AGENTS.md rule 13). No network call is made, no HBAR is spent and nothing
 * leaves the browser. The topic ID, the transaction IDs and the consensus timestamps are generated
 * locally and only follow Hedera's formats. The screen labels every receipt "simulated".
 *
 * What IS real here: the message hash (SHA-256), the running hash chain (SHA-384) and the signature
 * checks in `verifyChain`. Editing any stored receipt breaks the chain from that receipt on.
 *
 * A real adapter would implement `LedgerAdapter` with `TopicMessageSubmitTransaction` from the Hedera
 * SDK, behind a server that holds the operator key. See ./README.md.
 */
import { canonicalHash, hexToBytes, sha384Hex } from "@/features/trust-ledger/canonical";
import type { TrustActor } from "@/features/trust-ledger/keys";
import { fingerprintOf } from "@/features/trust-ledger/keys";
import {
  verifySignedRecord,
  type SignedRecord,
  type TrustActionKind,
  type TrustPayload,
} from "@/features/trust-ledger/sign";

export const MOCK_ADAPTER = true;

/** Fixed, simulated topic. Hedera format `shard.realm.num`. */
export const SIMULATED_TOPIC_ID = "0.0.481516";
/** Fixed, simulated payer account used in transaction IDs. */
export const SIMULATED_OPERATOR_ACCOUNT = "0.0.700342";

export const HEDERA_ENTITY_ID = /^0\.0\.\d{6}$/;
export const HEDERA_TRANSACTION_ID = /^0\.0\.\d+@\d+\.\d{9}$/;
export const HEDERA_CONSENSUS_TIMESTAMP = /^\d+\.\d{9}$/;

const STORAGE_KEY = "waselcare.trust-ledger.v1";
/** Hedera starts a topic's running hash from 48 zero bytes. */
export const GENESIS_RUNNING_HASH = "0".repeat(96);

export type LedgerMode = "simulated" | "testnet";

export interface AnchorRequest {
  kind: TrustActionKind;
  actor: TrustActor;
  /** The ID of the record the action is about (note, dispense, grant, fact…). */
  subjectId: string;
  payload: TrustPayload;
  record: SignedRecord;
}

export interface LedgerReceipt extends AnchorRequest {
  mode: LedgerMode;
  simulated: true;
  signerFingerprint: string;
  topicId: string;
  transactionId: string;
  sequenceNumber: number;
  /** Hedera format `seconds.nanoseconds`. */
  consensusTimestamp: string;
  /** SHA-256 of the canonical anchored message, hex. */
  messageHash: string;
  /** SHA-384(previous running hash ‖ message hash), hex. */
  runningHash: string;
}

export interface ChainCheck {
  ok: boolean;
  checked: number;
  /** Sequence number of the first receipt that fails, if any. */
  brokenAt: number | null;
  reason: string;
}

export interface LedgerAdapter {
  readonly mode: LedgerMode;
  readonly simulated: boolean;
  anchor(request: AnchorRequest): Promise<LedgerReceipt>;
  getReceipts(): LedgerReceipt[];
  verifyChain(receipts?: LedgerReceipt[]): Promise<ChainCheck>;
}

// ---------------------------------------------------------------------------------------------------
// Session storage, never trusted to be there: private mode, quota and SSR all fall back to memory.

let memoryReceipts: LedgerReceipt[] = [];
const listeners = new Set<() => void>();

function readStore(): LedgerReceipt[] {
  try {
    if (typeof window === "undefined" || !window.sessionStorage) return memoryReceipts;
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return memoryReceipts;
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as LedgerReceipt[]) : memoryReceipts;
  } catch {
    return memoryReceipts;
  }
}

function writeStore(receipts: LedgerReceipt[]): void {
  memoryReceipts = receipts;
  try {
    if (typeof window !== "undefined" && window.sessionStorage) {
      window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(receipts));
    }
  } catch {
    // Memory copy above is enough for this page.
  }
  listeners.forEach((listener) => listener());
}

/** Called whenever a receipt is added. Returns the unsubscribe function. */
export function subscribeToLedger(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Erases this session's receipts. For tests and the demo reset. */
export function clearLedger(): void {
  memoryReceipts = [];
  try {
    if (typeof window !== "undefined" && window.sessionStorage) window.sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // ignore
  }
  listeners.forEach((listener) => listener());
}

// ---------------------------------------------------------------------------------------------------

/** The part of a receipt the message hash covers: what was submitted, not the ledger's own fields. */
export function anchoredMessage(r: AnchorRequest) {
  return { kind: r.kind, actor: r.actor, subjectId: r.subjectId, payload: r.payload, record: r.record };
}

export async function nextRunningHash(previousRunningHash: string, messageHash: string): Promise<string> {
  const prev = hexToBytes(previousRunningHash);
  const msg = hexToBytes(messageHash);
  const joined = new Uint8Array(prev.length + msg.length);
  joined.set(prev, 0);
  joined.set(msg, prev.length);
  return sha384Hex(joined);
}

let lastNanos = BigInt(0);

/** Strictly increasing `seconds.nanoseconds`, from the local clock. Simulated consensus. */
function simulatedConsensus(now: Date): { seconds: bigint; nanos: bigint } {
  let total = BigInt(now.getTime()) * BigInt(1_000_000) + BigInt(Math.floor(Math.random() * 1_000_000));
  if (total <= lastNanos) total = lastNanos + BigInt(1);
  lastNanos = total;
  return { seconds: total / BigInt(1_000_000_000), nanos: total % BigInt(1_000_000_000) };
}

function hederaTime(seconds: bigint, nanos: bigint): string {
  return `${seconds}.${nanos.toString().padStart(9, "0")}`;
}

export async function verifyReceiptChain(receipts: LedgerReceipt[]): Promise<ChainCheck> {
  let previous = GENESIS_RUNNING_HASH;
  for (let i = 0; i < receipts.length; i += 1) {
    const r = receipts[i];
    const fail = (reason: string): ChainCheck => ({ ok: false, checked: i + 1, brokenAt: r.sequenceNumber ?? i + 1, reason });
    if (r.sequenceNumber !== i + 1) return fail(`Receipt ${i + 1} has sequence number ${r.sequenceNumber}.`);
    const signature = await verifySignedRecord(r.kind, r.payload, r.actor, r.record);
    if (!signature.ok) return fail(`Receipt #${r.sequenceNumber}: ${signature.reason}`);
    const messageHash = await canonicalHash(anchoredMessage(r));
    if (messageHash !== r.messageHash) return fail(`Receipt #${r.sequenceNumber}: the anchored message was changed.`);
    const running = await nextRunningHash(previous, messageHash);
    if (running !== r.runningHash) return fail(`Receipt #${r.sequenceNumber}: the running hash does not follow from the one before.`);
    previous = running;
  }
  return {
    ok: true,
    checked: receipts.length,
    brokenAt: null,
    reason: receipts.length === 0 ? "No receipts in this session yet." : `All ${receipts.length} receipts check out.`,
  };
}

export interface SimulatedAdapterOptions {
  now?: () => Date;
}

export function createSimulatedHederaAdapter({ now = () => new Date() }: SimulatedAdapterOptions = {}): LedgerAdapter {
  // One anchor at a time, so sequence numbers and the running hash never race.
  let queue: Promise<unknown> = Promise.resolve();

  async function anchorNow(request: AnchorRequest): Promise<LedgerReceipt> {
    const existing = readStore();
    const last = existing[existing.length - 1];
    const messageHash = await canonicalHash(anchoredMessage(request));
    const runningHash = await nextRunningHash(last?.runningHash ?? GENESIS_RUNNING_HASH, messageHash);
    const at = now();
    const consensus = simulatedConsensus(at);
    // Valid start a little before consensus, as for a real transaction.
    const startNanos = consensus.seconds * BigInt(1_000_000_000) + consensus.nanos - BigInt(2_000_000_000);
    const receipt: LedgerReceipt = {
      ...request,
      mode: "simulated",
      simulated: true,
      signerFingerprint: await fingerprintOf(request.record.publicKey),
      topicId: SIMULATED_TOPIC_ID,
      transactionId: `${SIMULATED_OPERATOR_ACCOUNT}@${hederaTime(startNanos / BigInt(1_000_000_000), startNanos % BigInt(1_000_000_000))}`,
      sequenceNumber: (last?.sequenceNumber ?? 0) + 1,
      consensusTimestamp: hederaTime(consensus.seconds, consensus.nanos),
      messageHash,
      runningHash,
    };
    writeStore([...existing, receipt]);
    return receipt;
  }

  return {
    mode: "simulated",
    simulated: true,
    anchor(request) {
      const next = queue.then(() => anchorNow(request));
      queue = next.catch(() => undefined);
      return next;
    },
    getReceipts: readStore,
    verifyChain: (receipts) => verifyReceiptChain(receipts ?? readStore()),
  };
}

export const simulatedHederaAdapter: LedgerAdapter = createSimulatedHederaAdapter();

export function ledgerMode(): LedgerMode {
  const raw = (process.env.NEXT_PUBLIC_LEDGER_MODE ?? "simulated").trim().toLowerCase();
  if (raw === "" || raw === "simulated") return "simulated";
  if (raw === "testnet") return "testnet";
  throw new Error(`Unknown NEXT_PUBLIC_LEDGER_MODE "${raw}". Use "simulated".`);
}

/** The adapter for the configured mode. Only "simulated" exists. */
export function getLedgerAdapter(mode: LedgerMode = ledgerMode()): LedgerAdapter {
  if (mode === "testnet") {
    throw new Error(
      'Hedera testnet mode is not implemented. Set NEXT_PUBLIC_LEDGER_MODE to "simulated" (the default).',
    );
  }
  return simulatedHederaAdapter;
}
