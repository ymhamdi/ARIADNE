"use client";

import React, { useState } from "react";
import { Alert, Badge, Button, Card } from "@/components/ui";
import type { PharmacyApi } from "@/features/pharmacy-workspace/api";
import { DispenseHistory } from "@/features/pharmacy-workspace/components/DispenseHistory";
import { DispensePanel } from "@/features/pharmacy-workspace/components/DispensePanel";
import { PrescriptionLookup } from "@/features/pharmacy-workspace/components/PrescriptionLookup";
import { ReviewFlagForm } from "@/features/pharmacy-workspace/components/ReviewFlagForm";
import type { PharmacyPrescriptionDTO, PrescriptionStatus } from "@/features/pharmacy-workspace/types";

const STATUS: Record<PrescriptionStatus, { label: string; tone: "success" | "info" | "neutral" | "danger" }> = {
  draft: { label: "Not signed", tone: "danger" },
  signed: { label: "Ready to dispense", tone: "info" },
  partially_dispensed: { label: "Partially dispensed", tone: "info" },
  dispensed: { label: "Fully dispensed", tone: "success" },
  cancelled: { label: "Cancelled", tone: "danger" },
  expired: { label: "Expired", tone: "danger" },
};

export interface PharmacyWorkspaceProps {
  api: PharmacyApi;
  now?: () => Date;
}

export function PharmacyWorkspace({ api, now }: PharmacyWorkspaceProps) {
  const [prescription, setPrescription] = useState<PharmacyPrescriptionDTO | null>(null);
  const [historyRefresh, setHistoryRefresh] = useState(0);

  return (
    <div className="space-y-4">
      <Alert tone="info" title="Prescription view only">
        You see the prescribed lines and what remains to dispense. Patient history, diagnoses and
        documents are not available in the pharmacy workspace.
      </Alert>

      {!prescription ? (
        <Card
          title="Verify a prescription"
          subtitle="Ask the patient for the prescription number and the verification code."
          action={api.isMock ? <Badge tone="warning">Synthetic demo data</Badge> : undefined}
        >
          <PrescriptionLookup api={api} onVerified={setPrescription} />
        </Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card
            className="lg:col-span-2"
            title={`Prescription for ${prescription.patient_reference}`}
            subtitle={`${prescription.prescriber_name} · ${prescription.prescriber_org_name} · valid until ${new Date(
              prescription.valid_until,
            ).toLocaleDateString("en-GB")}`}
            action={<Badge tone={STATUS[prescription.status].tone}>{STATUS[prescription.status].label}</Badge>}
          >
            {prescription.allergy_alert && prescription.allergy_alert.length > 0 && (
              <Alert tone="warning" title="Recorded allergy" className="mb-3">
                {prescription.allergy_alert.join(", ")}. Check before dispensing.
              </Alert>
            )}
            <DispensePanel
              api={api}
              prescription={prescription}
              now={now}
              onDispensed={(_event, updated) => {
                setPrescription(updated);
                setHistoryRefresh((n) => n + 1);
              }}
            />
            <Button className="mt-4" variant="ghost" size="sm" onClick={() => setPrescription(null)}>
              Verify another prescription
            </Button>
          </Card>
          <Card title="Ask the prescriber">
            <ReviewFlagForm api={api} prescriptionId={prescription.prescription_id} />
          </Card>
        </div>
      )}

      <DispenseHistory api={api} refreshKey={historyRefresh} />
    </div>
  );
}
