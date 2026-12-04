"use client";

import React, { useEffect, useState } from "react";
import { Alert, Badge, Card } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { PharmacyApi } from "@/features/pharmacy-workspace/api";
import type { PharmacyDispenseHistoryDTO } from "@/features/pharmacy-workspace/types";
import { RecordTrustSeal } from "@/features/trust-ledger/components/TrustSeal";

const DATE_TIME = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Africa/Tunis",
});

export interface DispenseHistoryProps {
  api: PharmacyApi;
  refreshKey?: number;
}

export function DispenseHistory({ api, refreshKey = 0 }: DispenseHistoryProps) {
  const [history, setHistory] = useState<PharmacyDispenseHistoryDTO | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api
      .getDispenseHistory(20, 0)
      .then((h) => alive && setHistory(h))
      .catch(
        (err) =>
          alive &&
          setError(err instanceof WaselCareApiError ? err.message : "The dispense log could not be loaded."),
      );
    return () => {
      alive = false;
    };
  }, [api, refreshKey]);

  // Real dispenses, but a log the BFF still serves from its MOCK_ADAPTER: an empty or synthetic list
  // would contradict what the pharmacist just did.
  if (history?.is_mock && !api.isMock) {
    return (
      <Card title="This pharmacy's dispense log">
        <p className="text-sm text-slate-600">
          The log is not connected yet. Your dispenses are recorded on each prescription, but they are not
          listed here.
        </p>
      </Card>
    );
  }

  return (
    <Card
      title="This pharmacy's dispense log"
      subtitle="Only dispenses recorded by your pharmacy."
      action={history?.is_mock ? <Badge tone="warning">Synthetic demo data</Badge> : undefined}
    >
      {error && <Alert tone="danger">{error}</Alert>}
      {!error && !history && <p className="text-sm text-slate-500">Loading…</p>}
      {history && history.items.length === 0 && (
        <p className="text-sm text-slate-500">No dispenses recorded yet.</p>
      )}
      {history && history.items.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm" aria-label="Dispense log">
            <thead className="text-xs text-slate-500">
              <tr>
                <th className="py-1 pr-3 font-medium">When</th>
                <th className="py-1 pr-3 font-medium">Medicine</th>
                <th className="py-1 pr-3 font-medium">Qty</th>
                <th className="py-1 pr-3 font-medium">Remaining</th>
                <th className="py-1 pr-3 font-medium">Patient</th>
                <th className="py-1 pr-3 font-medium">Receipt</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {history.items.map((row) => (
                <tr key={row.dispense_id}>
                  <td className="py-1.5 pr-3">{DATE_TIME.format(new Date(row.dispensed_at))}</td>
                  <td className="py-1.5 pr-3">
                    {row.drug_name}
                    {row.dose_text ? ` ${row.dose_text}` : ""}
                  </td>
                  <td className="py-1.5 pr-3">{row.quantity_dispensed}</td>
                  <td className="py-1.5 pr-3">{row.remaining_quantity}</td>
                  <td className="py-1.5 pr-3">{row.patient_reference}</td>
                  <td className="py-1.5 pr-3">
                    <RecordTrustSeal subjectId={row.dispense_id} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
