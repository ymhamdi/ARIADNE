"use client";

import { useCareApi } from "@/features/patient-dashboard";
import { CaregiverHome, useCaregiverPortalApi } from "@/features/caregiver-access";

export default function CaregiverDashboardPage() {
  const portalApi = useCaregiverPortalApi();
  const careApi = useCareApi();
  return <CaregiverHome portalApi={portalApi} careApi={careApi} />;
}
