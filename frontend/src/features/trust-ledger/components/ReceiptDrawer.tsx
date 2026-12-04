"use client";

import React, { useEffect, useRef, useState } from "react";
import { FlaskConical, ShieldCheck, X } from "lucide-react";
import { Button } from "@/components/ui";
import type { LedgerReceipt } from "@/features/trust-ledger/ledger";
import { ACTION_LABELS, verifySignedRecord, type TrustPayload } from "@/features/trust-ledger/sign";

export interface ReceiptDrawerProps {
  receipt: LedgerReceipt;
  onClose: () => void;
}

interface CheckView {
  ok: boolean;
  text: string;
  /** Plain-language explanation. */
  detail?: string;
  /** A hash to show in monospace. */
  hash?: string | null;
}

/** Changes exactly one character of one value, in a copy. The receipt itself is never touched. */
export function tamperedCopy(payload: TrustPayload): { copy: TrustPayload; field: string } {
  const copy: TrustPayload = { ...payload };
  const keys = Object.keys(copy).sort();
  const field = keys.find((k) => typeof copy[k] === "string" && (copy[k] as string).length > 0);
  if (field) {
    const value = copy[field] as string;
    const first = value[0] === "x" ? "y" : "x";
    copy[field] = first + value.slice(1);
    return { copy, field };
  }
  const numeric = keys.find((k) => typeof copy[k] === "number");
  if (numeric) {
    copy[numeric] = (copy[numeric] as number) + 1;
    return { copy, field: numeric };
  }
  copy.__tampered = true;
  return { copy, field: "__tampered" };
}

/** One receipt field: the value in monospace (it is data), an optional note in the reading face. */
function Row({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="grid gap-0.5 py-2.5 sm:grid-cols-[10rem_1fr] sm:gap-3">
      <dt className="text-sm text-stone-500">{label}</dt>
      <dd className="text-sm text-stone-900">
        <span className="break-all font-mono text-[12.5px] leading-relaxed">{value}</span>
        {note && <span className="ml-1.5 text-xs text-stone-500">{note}</span>}
      </dd>
    </div>
  );
}

function Result({ check }: { check: CheckView }) {
  return (
    <div
      role="status"
      className={`rounded-md border p-3 text-sm ${
        check.ok ? "border-emerald-200 bg-emerald-50 text-emerald-900" : "border-rose-200 bg-rose-50 text-rose-900"
      }`}
    >
      <p className="font-semibold">
        <span aria-hidden="true">{check.ok ? "✓ " : "✗ "}</span>
        {check.text}
      </p>
      {check.detail && <p className="mt-1">{check.detail}</p>}
      {check.hash && (
        <p className="mt-1 text-xs">
          Recomputed hash <span className="break-all font-mono">{check.hash}</span>
        </p>
      )}
    </div>
  );
}

export function ReceiptDrawer({ receipt, onClose }: ReceiptDrawerProps) {
  const [verify, setVerify] = useState<CheckView | null>(null);
  const [tamper, setTamper] = useState<CheckView | null>(null);
  const [busy, setBusy] = useState(false);
  const closeButton = useRef<HTMLButtonElement>(null);
  const titleId = `receipt-${receipt.sequenceNumber}-title`;

  useEffect(() => {
    closeButton.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function verifyNow() {
    setBusy(true);
    const result = await verifySignedRecord(receipt.kind, receipt.payload, receipt.actor, receipt.record);
    setVerify({ ok: result.ok, text: result.ok ? "Signature valid" : "Signature invalid", detail: result.reason });
    setBusy(false);
  }

  async function tamperTest() {
    setBusy(true);
    const { copy, field } = tamperedCopy(receipt.payload);
    const result = await verifySignedRecord(receipt.kind, copy, receipt.actor, receipt.record);
    setTamper({
      ok: result.ok,
      text: result.ok
        ? "Unexpected: the changed copy still verified"
        : `Changed one character of "${field}" in a copy: verification fails`,
      detail: `${result.reason} The stored receipt was not changed.`,
      hash: result.recomputedHash,
    });
    setBusy(false);
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div aria-hidden="true" className="absolute inset-0 bg-stone-900/30" onClick={onClose} />
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="relative flex h-full w-full max-w-lg flex-col overflow-y-auto bg-white shadow-xl"
      >
        <header className="flex items-start justify-between gap-3 border-b border-stone-200 px-5 py-4">
          <div>
            <h2 id={titleId} className="font-[family-name:var(--font-display),ui-serif,Georgia,serif] text-xl font-medium text-stone-900">
              {ACTION_LABELS[receipt.kind]}
            </h2>
            <p className="mt-1 inline-flex items-center gap-1.5 rounded-[4px] border border-violet-300 bg-violet-50 px-2 py-0.5 font-mono text-[11px] font-medium text-violet-900">
              <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5" />
              Receipt · Hedera (simulated)
            </p>
          </div>
          <button
            ref={closeButton}
            type="button"
            onClick={onClose}
            aria-label="Close the receipt"
            className="rounded-md p-1.5 text-stone-500 hover:bg-stone-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500/60"
          >
            <X aria-hidden="true" className="h-5 w-5" />
          </button>
        </header>

        <div className="space-y-4 px-5 py-4">
          <p className="rounded-md border border-stone-200 bg-stone-50 p-3 text-xs leading-relaxed text-stone-700">
            <strong>Real:</strong> the hash and the signature, made by this browser with Web Crypto.{" "}
            <strong>Simulated:</strong> the anchoring. No network call was made; the topic, transaction ID and
            consensus time are generated locally. This receipt does not say who verified the information:
            the record keeps its own status label.
          </p>

          <dl className="divide-y divide-stone-100">
            <Row label="Content hash (SHA-256)" value={receipt.record.hash} />
            <Row label="Algorithm" value={receipt.record.algorithm} />
            <Row label="Signer key" value={receipt.signerFingerprint} note={`${receipt.actor}, this browser session`} />
            <Row label="Topic" value={receipt.topicId} note="simulated" />
            <Row label="Transaction ID" value={receipt.transactionId} note="simulated" />
            <Row label="Sequence number" value={String(receipt.sequenceNumber)} />
            <Row label="Consensus time" value={receipt.consensusTimestamp} note="simulated" />
            <Row label="Running hash (SHA-384)" value={receipt.runningHash} />
          </dl>

          <p className="text-sm text-stone-500" aria-disabled="true">
            Explorer link available in testnet mode
          </p>

          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => void verifyNow()} disabled={busy}>
              <ShieldCheck aria-hidden="true" className="mr-1.5 h-4 w-4" />
              Verify now
            </Button>
            <Button size="sm" variant="secondary" onClick={() => void tamperTest()} disabled={busy}>
              <FlaskConical aria-hidden="true" className="mr-1.5 h-4 w-4" />
              Tamper test
            </Button>
          </div>

          {verify && <Result check={verify} />}
          {tamper && <Result check={tamper} />}
        </div>
      </section>
    </div>
  );
}
