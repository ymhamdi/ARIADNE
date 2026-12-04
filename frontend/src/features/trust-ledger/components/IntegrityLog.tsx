"use client";

import React, { useState } from "react";
import { Link2 } from "lucide-react";
import { Alert, Button, Card } from "@/components/ui";
import { useLedgerReceipts } from "@/features/trust-ledger/hooks";
import { getLedgerAdapter, type ChainCheck } from "@/features/trust-ledger/ledger";
import { ACTION_LABELS } from "@/features/trust-ledger/sign";
import { TrustSeal } from "@/features/trust-ledger/components/TrustSeal";

const TIME = new Intl.DateTimeFormat("en-GB", { timeStyle: "medium", timeZone: "Africa/Tunis" });

/** This browser session's receipts, and a check of the whole hash chain. */
export function IntegrityLog({ className }: { className?: string }) {
  const { receipts, error } = useLedgerReceipts();
  const [check, setCheck] = useState<ChainCheck | null>(null);
  const [busy, setBusy] = useState(false);

  async function verifyChain() {
    setBusy(true);
    try {
      setCheck(await getLedgerAdapter().verifyChain());
    } catch (err) {
      setCheck({
        ok: false,
        checked: 0,
        brokenAt: null,
        reason: err instanceof Error ? err.message : "The chain could not be checked.",
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card
      className={className}
      title="Integrity log"
      subtitle="Signed actions in this browser session. Signatures are real; Hedera anchoring is simulated."
    >
      {error && <Alert tone="warning">{error}</Alert>}
      {!error && receipts.length === 0 && (
        <p className="text-sm text-stone-500">No signed actions in this session yet.</p>
      )}
      {receipts.length > 0 && (
        <ol aria-label="Signed actions" className="divide-y divide-stone-100">
          {[...receipts].reverse().map((r) => (
            <li key={`${r.sequenceNumber}-${r.transactionId}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2">
              <span className="w-8 font-mono text-xs text-stone-500">#{r.sequenceNumber}</span>
              <span className="min-w-0 grow text-sm text-stone-800">
                {ACTION_LABELS[r.kind]}
                <span className="ml-2 font-mono text-[11px] text-stone-500">{r.record.hash.slice(0, 12)}…</span>
              </span>
              <time className="text-xs text-stone-500" dateTime={r.record.signedAt}>
                {TIME.format(new Date(r.record.signedAt))}
              </time>
              <TrustSeal state={{ status: "signed", receipt: r }} />
            </li>
          ))}
        </ol>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Button size="sm" variant="secondary" onClick={() => void verifyChain()} disabled={busy}>
          <Link2 aria-hidden="true" className="mr-1.5 h-4 w-4" />
          {busy ? "Checking…" : "Verify whole chain"}
        </Button>
        {check && (
          <p role="status" className={`text-sm font-medium ${check.ok ? "text-emerald-800" : "text-rose-800"}`}>
            <span aria-hidden="true">{check.ok ? "✓ " : "✗ "}</span>
            {check.reason}
          </p>
        )}
      </div>
    </Card>
  );
}
