/**
 * Signs and anchors a clinical action AFTER it succeeded on the server.
 *
 * `recordTrustedAction` never throws and never blocks: the action already stands. If signing or
 * anchoring fails, the seal reads "Not signed" and the reason is kept for the receipt panel.
 */
import { getLedgerAdapter, type LedgerReceipt } from "@/features/trust-ledger/ledger";
import type { TrustActor } from "@/features/trust-ledger/keys";
import { signRecord, type TrustActionKind, type TrustPayload } from "@/features/trust-ledger/sign";

export type SealState =
  | { status: "signing" }
  | { status: "signed"; receipt: LedgerReceipt }
  | { status: "unsigned"; reason: string };

export interface TrustedAction {
  kind: TrustActionKind;
  actor: TrustActor;
  /** ID of the record the action is about. The seal is looked up by it. */
  subjectId: string;
  payload: TrustPayload;
}

const states = new Map<string, SealState>();
const listeners = new Set<() => void>();

function setState(subjectId: string, state: SealState) {
  states.set(subjectId, state);
  listeners.forEach((listener) => listener());
}

export function subscribeToSeals(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** The seal for a record: this page's latest attempt, else the latest receipt stored this session. */
export function getSealState(subjectId: string): SealState | null {
  const local = states.get(subjectId);
  if (local) return local;
  try {
    const receipts = getLedgerAdapter().getReceipts();
    for (let i = receipts.length - 1; i >= 0; i -= 1) {
      if (receipts[i].subjectId === subjectId) return { status: "signed", receipt: receipts[i] };
    }
  } catch {
    // An unavailable ledger means no seal to show, not an error on the clinical screen.
  }
  return null;
}

export async function recordTrustedAction(action: TrustedAction): Promise<SealState> {
  setState(action.subjectId, { status: "signing" });
  let result: SealState;
  try {
    const record = await signRecord(action.kind, action.payload, action.actor);
    const receipt = await getLedgerAdapter().anchor({ ...action, record });
    result = { status: "signed", receipt };
  } catch (err) {
    result = { status: "unsigned", reason: err instanceof Error ? err.message : "Signing failed." };
  }
  setState(action.subjectId, result);
  return result;
}

/** For tests. */
export function resetSealStates(): void {
  states.clear();
  listeners.forEach((listener) => listener());
}
