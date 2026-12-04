# Trust ledger (frontend only)

Every important clinical action gets a cryptographic signature and a receipt in the style of the Hedera
Consensus Service. **The cryptography is real. The ledger is simulated.**

## What it covers

| Action | Where | Signer (demo role) |
|---|---|---|
| Clinical note signed | `doctor-workspace/components/ClinicalNoteEditor.tsx` | doctor |
| Medicine dispensed | `pharmacy-workspace/components/DispensePanel.tsx`, seal also in `DispenseHistory.tsx` | pharmacist |
| Caregiver access offered (invitation) | `caregiver-access/components/SharingCenter.tsx` | patient |
| Caregiver access removed | `caregiver-access/components/GrantCard.tsx` | patient |
| Fact confirmed or corrected | `document-vault/components/FactReviewCard.tsx` | patient |

Signing runs **after** the server answered with success. It never blocks, delays or replaces the API call.
If it fails, the action still stands and the seal reads "Not signed".

The **Integrity log** (`IntegrityLog`) is on the patient's Sharing page and in the pharmacy workspace.

## What is real

* **Hashes.** `canonical.ts` writes the payload as canonical JSON (keys sorted at every level, no
  whitespace) and hashes it with SHA-256 through `crypto.subtle`.
* **Signatures.** `keys.ts` makes one key pair per demo role per page session, with Web Crypto: Ed25519
  (Hedera's native key type) when the browser has it, ECDSA P-256 otherwise. Private keys are
  **non-extractable** and live in memory only: never in localStorage, sessionStorage, a cookie or a log.
  `sign.ts` signs the 32 hash bytes. The kind of action and the signer role are inside what is signed.
* **Verification.** "Verify now" recomputes the hash from the stored payload and checks the signature
  with the public key. "Tamper test" changes one character in a **copy** of the payload and shows the
  check failing. The stored receipt is never changed.
* **The chain.** Each receipt has a running hash = SHA-384(previous running hash ‖ message hash), starting
  from 48 zero bytes. "Verify whole chain" recomputes every signature, message hash and running hash and
  checks that the sequence numbers follow each other. Editing any past receipt breaks the chain from that
  receipt on.

## What is simulated

`ledger.ts` is a `MOCK_ADAPTER` (AGENTS.md rule 13).

* **Anchoring.** No network call, no HBAR, no Hedera SDK. Receipts are kept in `sessionStorage` (every read
  and write in `try/catch`, with a memory fallback).
* **IDs.** The topic `0.0.481516` and the payer account in transaction IDs (`0.0.700342@seconds.nanos`) are
  fixed values that only follow Hedera's formats. They exist on no network, so there is **no HashScan link**;
  the receipt shows "Explorer link available in testnet mode" as plain text.
* **Consensus timestamps and sequence numbers** come from the browser clock and a counter.
* Every seal and receipt says "simulated" on screen.

## Limits

* A key proves that **the same browser session** signed. It is **not tied to a verified identity**, and a
  page reload makes new keys.
* **The backend does not check these signatures.** They are not part of any API contract.
* A seal is not a verification status (AGENTS.md rule 2). "Patient Confirmed" or "Clinician Verified" still
  comes only from `ProvenanceBadge`. The seal is drawn differently on purpose: square corners, monospace,
  violet, a shield.
* Payloads hold identifiers and decisions, not free clinical text. A note is signed through the SHA-256 of
  its body, a fact through the hash of its values.

## Configuration

`NEXT_PUBLIC_LEDGER_MODE` defaults to `simulated`, the only mode implemented. `testnet` throws
"Hedera testnet mode is not implemented"; the action still stands and the seal reads "Not signed".

## Plugging in a real Hedera Consensus Service adapter later

1. Keep `LedgerAdapter` (`anchor`, `getReceipts`, `verifyChain`) as the seam. The UI only talks to it.
2. Submit from a **backend** service that holds the operator key, never from the browser: the browser
   sends the signed record, the server sends a `TopicMessageSubmitTransaction` to a topic it created,
   and returns the real transaction ID, consensus timestamp, sequence number and running hash from the
   transaction receipt / mirror node.
3. Add the `testnet` branch in `getLedgerAdapter()` that calls that endpoint, and only then show a HashScan
   link built from the real transaction ID.
4. Bind signer keys to authenticated accounts on the server and verify signatures there before anchoring.
5. Hedera computes its running hash over more fields than this simulation (topic, sequence number,
   consensus time). `verifyChain` must then follow the network's own formula, or rely on the mirror node.

## Tests

`frontend/tests/trust-ledger/`: canonical hash stable under key order, sign then verify, tampered payload
fails, edited past receipt breaks `verifyChain`, Hedera-format IDs, the seal always says "simulated", and
the drawer's tamper test.
