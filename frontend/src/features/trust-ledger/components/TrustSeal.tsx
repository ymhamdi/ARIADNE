"use client";

import React, { useRef, useState } from "react";
import { Loader2, ShieldCheck, ShieldOff } from "lucide-react";
import type { SealState } from "@/features/trust-ledger/actions";
import { useSeal } from "@/features/trust-ledger/hooks";
import { ReceiptDrawer } from "@/features/trust-ledger/components/ReceiptDrawer";

/**
 * A cryptographic receipt marker, NOT a verification status (AGENTS.md rule 2).
 *
 * It says "this browser session signed this action"; it never says who verified the information.
 * It is drawn on purpose unlike `Badge`/`ProvenanceBadge`: square corners, monospace text, violet ink
 * and a shield. It always carries the word "simulated", because the ledger anchoring is.
 */
export interface TrustSealProps {
  state: SealState;
  className?: string;
}

const BASE =
  "inline-flex items-center gap-1.5 rounded-[4px] border px-2 py-0.5 font-mono text-[11px] font-medium leading-5 tracking-tight";

export function TrustSeal({ state, className = "" }: TrustSealProps) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);

  if (state.status === "signing") {
    return (
      <span role="status" className={`${BASE} border-violet-200 bg-white text-violet-800 ${className}`}>
        <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
        Signing… · Hedera (simulated)
      </span>
    );
  }

  if (state.status === "unsigned") {
    return (
      <span
        title={`The action itself was saved. Only the receipt is missing: ${state.reason}`}
        className={`${BASE} border-dashed border-stone-300 bg-white text-stone-600 ${className}`}
      >
        <ShieldOff aria-hidden="true" className="h-3.5 w-3.5" />
        Not signed · Hedera (simulated)
      </span>
    );
  }

  return (
    <>
      <button
        ref={trigger}
        type="button"
        aria-haspopup="dialog"
        aria-label={`Signed · Hedera (simulated). Open the receipt for sequence ${state.receipt.sequenceNumber}`}
        onClick={() => setOpen(true)}
        className={`${BASE} border-violet-300 bg-violet-50 text-violet-900 hover:bg-violet-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500/60 focus-visible:ring-offset-1 ${className}`}
      >
        <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5" />
        Signed · Hedera (simulated)
      </button>
      {open && (
        <ReceiptDrawer
          receipt={state.receipt}
          onClose={() => {
            setOpen(false);
            trigger.current?.focus();
          }}
        />
      )}
    </>
  );
}

/** The seal for one record, or nothing if no action on it was signed in this session. */
export function RecordTrustSeal({ subjectId, className }: { subjectId: string | null | undefined; className?: string }) {
  const state = useSeal(subjectId);
  return state ? <TrustSeal state={state} className={className} /> : null;
}
