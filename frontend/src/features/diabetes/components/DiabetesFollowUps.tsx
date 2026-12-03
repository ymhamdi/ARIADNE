import React from "react";
import { Badge, ProvenanceBadge } from "@/components/ui";
import type {
  DiabetesFollowUpDTO,
  DiabetesSymptomReportDTO,
} from "@/features/diabetes/types";

interface DiabetesFollowUpsProps {
  followUps: DiabetesFollowUpDTO[];
  symptoms: DiabetesSymptomReportDTO[];
}

export function DiabetesFollowUps({ followUps, symptoms }: DiabetesFollowUpsProps) {
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      <div className="space-y-2">
        <h3 className="text-sm font-semibold text-slate-900">Diabetes follow-up schedule</h3>
        {followUps.length === 0 ? (
          <p className="text-sm text-slate-500">No follow-up checks scheduled yet.</p>
        ) : (
          <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
            {followUps.map((item) => (
              <li
                key={item.id}
                className="flex items-center justify-between gap-2 px-3 py-2 text-sm"
              >
                <div>
                  <div className="font-medium text-slate-900">{item.outstanding_test}</div>
                  <div className="text-xs text-slate-500">Due {item.due_date}</div>
                </div>
                <Badge tone={item.pending_result ? "warning" : "success"}>
                  {item.pending_result ? "Status pending / unknown" : "Completed"}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="space-y-2">
        <h3 className="text-sm font-semibold text-slate-900">Reported diabetes symptoms</h3>
        {symptoms.length === 0 ? (
          <p className="text-sm text-slate-500">No symptoms reported.</p>
        ) : (
          <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
            {symptoms.slice(0, 5).map((sym) => (
              <li
                key={sym.id}
                className="flex items-center justify-between gap-2 px-3 py-2 text-sm"
              >
                <div>
                  <div className="font-medium text-slate-900">
                    {sym.symptom_name} (grade {sym.severity_grade}/5)
                  </div>
                  {sym.patient_note && (
                    <div className="text-xs text-slate-500">{sym.patient_note}</div>
                  )}
                </div>
                <ProvenanceBadge status={sym.verification_status} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
