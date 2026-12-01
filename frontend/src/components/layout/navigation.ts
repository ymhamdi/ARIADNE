import {
  ClipboardList,
  Compass,
  FileText,
  HeartPulse,
  Hospital,
  LayoutDashboard,
  ScrollText,
  Share2,
  UserCog,
  UserRound,
  Users,
  type LucideIcon,
} from 'lucide-react';

import type { Role } from '@/types/api';

export interface NavItem {
  to: string;
  /** `common` i18n key of the full label (sidebar, "Plus" drawer). */
  labelKey: string;
  /** `common` i18n key of the short label (phone bottom bar). */
  shortLabelKey: string;
  icon: LucideIcon;
  /** Active on the exact path only (dashboards). */
  end?: boolean;
  /** Other path prefixes that also mark the item active. */
  activePrefixes?: string[];
  /** Kept in the phone bottom bar when the role has more than 5 items. */
  mobilePrimary?: boolean;
}

const directory: NavItem = {
  to: '/directory',
  labelKey: 'nav.directory',
  shortLabelKey: 'nav.short.directory',
  icon: Hospital,
};

const profile: NavItem = {
  to: '/profile',
  labelKey: 'nav.profile',
  shortLabelKey: 'nav.short.profile',
  icon: UserRound,
};

const sharedPatients = (to: string): NavItem => ({
  to,
  labelKey: 'nav.sharedPatients',
  shortLabelKey: 'nav.short.sharedPatients',
  icon: Users,
  end: true,
  activePrefixes: ['/shared/'],
});

/** Role-based navigation (docs/ARCHITECTURE.md §9.1). */
export const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  patient: [
    {
      to: '/patient',
      labelKey: 'nav.dashboard',
      shortLabelKey: 'nav.short.dashboard',
      icon: LayoutDashboard,
      end: true,
      mobilePrimary: true,
    },
    {
      to: '/patient/navigator',
      labelKey: 'nav.navigator',
      shortLabelKey: 'nav.short.navigator',
      icon: Compass,
      mobilePrimary: true,
    },
    directory,
    {
      to: '/patient/documents',
      labelKey: 'nav.documents',
      shortLabelKey: 'nav.short.documents',
      icon: FileText,
      mobilePrimary: true,
    },
    {
      to: '/patient/preparations',
      labelKey: 'nav.preparations',
      shortLabelKey: 'nav.short.preparations',
      icon: ClipboardList,
    },
    {
      to: '/patient/care',
      labelKey: 'nav.care',
      shortLabelKey: 'nav.short.care',
      icon: HeartPulse,
      mobilePrimary: true,
    },
    {
      to: '/patient/sharing',
      labelKey: 'nav.sharing',
      shortLabelKey: 'nav.short.sharing',
      icon: Share2,
    },
    profile,
  ],
  doctor: [sharedPatients('/doctor'), directory, profile],
  caregiver: [sharedPatients('/caregiver'), directory, profile],
  admin: [
    {
      to: '/admin',
      labelKey: 'nav.dashboard',
      shortLabelKey: 'nav.short.dashboard',
      icon: LayoutDashboard,
      end: true,
    },
    { to: '/admin/users', labelKey: 'nav.users', shortLabelKey: 'nav.short.users', icon: UserCog },
    {
      to: '/admin/centers',
      labelKey: 'nav.centers',
      shortLabelKey: 'nav.short.centers',
      icon: Hospital,
    },
    {
      to: '/admin/audit',
      labelKey: 'nav.audit',
      shortLabelKey: 'nav.short.audit',
      icon: ScrollText,
    },
    profile,
  ],
};

export const MAX_BOTTOM_ITEMS = 5;

function matchesPath(base: string, pathname: string, end = false): boolean {
  const path = pathname.length > 1 ? pathname.replace(/\/+$/, '') : pathname;
  return end ? path === base : path === base || path.startsWith(`${base}/`);
}

export function isNavItemActive(item: NavItem, pathname: string): boolean {
  return (
    matchesPath(item.to, pathname, item.end) ||
    (item.activePrefixes ?? []).some((prefix) => pathname.startsWith(prefix))
  );
}

/** Phone bottom bar: every item when ≤ 5, otherwise the primary ones + a "Plus" drawer. */
export function splitMobileNav(items: NavItem[]): { primary: NavItem[]; overflow: boolean } {
  if (items.length <= MAX_BOTTOM_ITEMS) return { primary: items, overflow: false };
  return {
    primary: items.filter((item) => item.mobilePrimary).slice(0, MAX_BOTTOM_ITEMS - 1),
    overflow: true,
  };
}
