export {
  activateConditionCase,
  listPatientConditionCases,
  updateConditionCaseStatus,
} from "@/features/conditions/api";
export {
  ConditionCaseBadges,
  type ConditionBadgeItem,
} from "@/features/conditions/ConditionCaseBadges";
export {
  ConditionModulesSlot,
  ConditionSlotPanel,
  type ConditionModulesSlotProps,
  type ConditionSlotRegistry,
  type ConditionSlotRenderer,
} from "@/features/conditions/ConditionModulesSlot";
export type {
  ConditionCaseCreateInput,
  ConditionCaseDTO,
  ConditionCaseStatus,
  ConditionModuleType,
  ConditionSlotProps,
} from "@/features/conditions/types";
