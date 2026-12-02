/**
 * Public surface of the Caregiver Access feature (Member 3).
 * Route pages import ONLY from this file.
 */
export { SharingCenter } from "@/features/caregiver-access/components/SharingCenter";
export type { SharingCenterProps } from "@/features/caregiver-access/components/SharingCenter";
export { GrantCard, caregiverLabel } from "@/features/caregiver-access/components/GrantCard";
export { InviteCaregiverForm, validUntil } from "@/features/caregiver-access/components/InviteCaregiverForm";
export { CaregiverHome } from "@/features/caregiver-access/components/CaregiverHome";
export type { CaregiverHomeProps } from "@/features/caregiver-access/components/CaregiverHome";
export { PatientSupportView } from "@/features/caregiver-access/components/PatientSupportView";
export {
  abilitiesOf,
  buildScope,
  CAREGIVER_ACTIONS,
  CAREGIVER_PERMISSION_OPTIONS,
  describeActions,
  type CaregiverAbilities,
  type CaregiverPermissionId,
  type CaregiverPermissionOption,
} from "@/features/caregiver-access/permissions";
export {
  createLiveCaregiverPortalApi,
  createLiveSharingApi,
  type CaregiverPortalApi,
  type SharingApi,
} from "@/features/caregiver-access/api";
export {
  buildSyntheticAccessHistory,
  buildSyntheticCaregiverLinks,
  buildSyntheticGrants,
  createMockCaregiverPortalApi,
  createMockSharingApi,
  SYNTHETIC_CAREGIVER_IDS,
} from "@/features/caregiver-access/mocks";
export {
  useCaregiverLinks,
  useCaregiverPortalApi,
  useSharing,
  useSharingApi,
} from "@/features/caregiver-access/hooks";
export type * from "@/features/caregiver-access/types";
export { CaregiverShell, CAREGIVER_NAV_ITEMS } from "@/features/caregiver-access/components/CaregiverShell";
