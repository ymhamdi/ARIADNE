"use client";

import { useEffect, useState } from "react";
import { getSealState, subscribeToSeals, type SealState } from "@/features/trust-ledger/actions";
import { getLedgerAdapter, subscribeToLedger, type LedgerReceipt } from "@/features/trust-ledger/ledger";

/** The seal for one record, kept current as signing finishes. `null` when nothing was signed. */
export function useSeal(subjectId: string | null | undefined): SealState | null {
  const [state, setState] = useState<SealState | null>(null);
  useEffect(() => {
    if (!subjectId) {
      setState(null);
      return;
    }
    const refresh = () => setState(getSealState(subjectId));
    refresh();
    const offSeals = subscribeToSeals(refresh);
    const offLedger = subscribeToLedger(refresh);
    return () => {
      offSeals();
      offLedger();
    };
  }, [subjectId]);
  return state;
}

/** This session's receipts, oldest first. */
export function useLedgerReceipts(): { receipts: LedgerReceipt[]; error: string | null } {
  const [value, setValue] = useState<{ receipts: LedgerReceipt[]; error: string | null }>({
    receipts: [],
    error: null,
  });
  useEffect(() => {
    const refresh = () => {
      try {
        setValue({ receipts: getLedgerAdapter().getReceipts(), error: null });
      } catch (err) {
        setValue({ receipts: [], error: err instanceof Error ? err.message : "The integrity log is unavailable." });
      }
    };
    refresh();
    return subscribeToLedger(refresh);
  }, []);
  return value;
}
