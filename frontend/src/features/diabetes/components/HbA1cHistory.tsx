import React from "react";
import { Badge, ProvenanceBadge } from "@/components/ui";
import type { HbA1cRecordDTO } from "@/features/diabetes/types";

export function HbA1cHistory({ records }: { records: HbA1cRecordDTO[] }) {
  return (
    <div className="space-y-2">
      <h3 className="text-sm font-semibold text-slate-900">HbA1c lab history</h3>
      {records.length === 0 ? (
        <p className="text-sm text-slate-500">No HbA1c lab results recorded yet.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-600">
              <tr>
                <th className="px-3 py-2 font-medium">Test date</th>
                <th className="px-3 py-2 font-medium">HbA1c</th>
                <th className="px-3 py-2 font-medium">Source</th>
                <th className="px-3 py-2 font-medium">Verification</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {records.map((rec) => (
                <tr key={rec.id}>
                  <td className="px-3 py-2 text-slate-800">{rec.test_date}</td>
                  <td className="px-3 py-2 font-semibold text-slate-900">{rec.value_percent}%</td>
                  <td className="px-3 py-2 text-xs text-slate-600">
                    {rec.source_document_id ? (
                      <Badge tone="info">Document {rec.source_document_id.slice(0, 8)}…</Badge>
                    ) : (
                      <span>Direct entry</span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    <ProvenanceBadge status={rec.verification_status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
